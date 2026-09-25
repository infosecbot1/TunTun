# Owner Lockout Remaining Consumer Test Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans only after ROOT dispatch. This source-only appendix grants no implementation/runtime authority.

**Goal:** Prove two existing required boundaries: a genuine old loopback proof cannot authorize after replacement, and the direct child-memory lower writer refuses the old retired owner proposal/grant.

**Architecture:** Extend the canonical-consumer fixture with an unused next-nonce proof from its genuine pre-reservation login. Add one separate child-memory fixture phase with an existing synthetic child identity, actual guardian consent, authentic staged memory/action evidence and a genuinely consumed old owner passkey grant. Both use the same original factory and connected replacement writer. No new production policy or source producer is introduced.

**Tech Stack:** Existing Python, pytest, real fixture WebAuthn/DPoP cryptography, SQLCipher, existing local authentication/consent/action/memory services.

## Global constraints and dependencies

- Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- ROOT alone edits Python and executes imports/tests/static/native operations. This author writes only this Markdown. No Git, network, installation, real credentials or installed state.
- Frozen main transaction plan: `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`. Canonical-consumer appendix: `74133a85c4fabfb6b14fba9bdbacd529dd7b06703df29481f38249a52b3ec84c`.
- Mandatory custody dependency: complete independently accepted `.superpowers/sdd/owner-lockout-fixture-custody-plan.md`, including `owner_original(factory)`, `_canonical_await(factory, coroutine)` and `_canonical_sql(factory, operation, *, commit=False)`. Do not stage this with the old task-done/factory-close-only fixture. The dependency supplies all registration, same-task primary-preserving exit, observation and deletion gates; do not duplicate them here.
- The coherent 0026 schema, marker readers/guards and replacement writer are prerequisites. Absent schema/helpers are not targeted consumer RED. This appendix does not release the held main plan.
- Preserve owner/child identities, guardian generation, consent and memory evidence. Never manufacture `AuthContext`, mutate retirement markers back to live, bypass service guards, manually mark a grant consumed, or create another factory.
- The synthetic existing child profile is baseline fixture state, not evidence of a family-enrollment producer or recovery qualification. Actual consent issuance, staged evidence and consumed grant below are real same-factory service operations. No fake provider receipt is used: local source receipts come from the existing authentic audit-backed local source producer.
- Exactly two new collected tests. They do not cover new-passkey qualification, family gates, producer races or a complete child-memory approval workflow.

## Task 1: Preserve the next unused proof from genuine old login

**Modify future files:** `tests/owner_lockout_support.py` and `tests/integration/storage/test_owner_lockout_transaction.py` after the canonical appendix and shared custody appendix.

**Consumes:** `OldCanonicalConsumers`, `_canonical_old_dpop`, `_public_jwk`, actual `verify_once`, real `LoopbackDpopVerifier`, `_canonical_test_finish` and `_canonical_test_snapshot` from the canonical appendix. **Produces:** `OldCanonicalConsumers.pending_loopback_proof`, `proof_public_jwk`, `pending_nonce`; one exact public proof-denial test.

- [ ] Append these non-default fields to `OldCanonicalConsumers`, after `created_at`:

```python
    pending_loopback_proof: LoopbackProofRequest
    proof_public_jwk: bytes
    pending_nonce: str
```

- [ ] In `_old_canonical_consumers`, immediately after the actual `verified_proof = await service.verify_once(...)`, construct the next unused proof. This uses the real returned nonce, not the consumed login nonce. Do not invoke `verify_once` on this second proof before retirement:

```python
    next_session = session.model_copy(update={"proof_nonce": verified_proof.next_nonce})
    pending_loopback_proof = _canonical_old_dpop(proof_private, next_session, clock)
```

Append these positional arguments to the existing `OldCanonicalConsumers(...)` construction, immediately after `utc_storage(clock.now())`:

```python
        pending_loopback_proof, _public_jwk(proof_private), verified_proof.next_nonce,
```

- [ ] Add this integration-module import:

```python
from tuntun_core.services.auth.dpop import LoopbackDpopVerifier
```

Append the complete test below. The module already imports `hashlib`, `pytest`, `utc_storage`, and the canonical helpers after applying the canonical appendix.

```python
@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retired_old_loopback_proof_denies_without_nonce_or_replay_write(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    request = old.pending_loopback_proof
    verified = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=old.proof_public_jwk,
    ).verify(request, expected_nonce=old.pending_nonce, now=case.clock.now())
    token_hash = hashlib.sha256(request.token.encode("ascii")).digest()
    assert verified.token_sha256 == token_hash

    def read_old(tx):
        proof = dict(tx.exec_driver_sql(
            "SELECT * FROM loopback_session_proofs WHERE token_sha256=?", (token_hash,),
        ).mappings().one())
        session = dict(tx.exec_driver_sql(
            "SELECT * FROM admin_sessions WHERE id=?",
            (str(old.context.principal.admin_session_id),),
        ).mappings().one())
        replay_count = tx.exec_driver_sql(
            "SELECT count(*) FROM loopback_dpop_replays WHERE jti_sha256=?",
            (verified.jti_sha256,),
        ).scalar_one()
        return proof, session, replay_count

    proof_before, session_before, replay_count = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_old),
    )
    assert proof_before["admin_session_id"] == session_before["id"]
    assert proof_before["proof_public_key_p256_jwk_json"] == old.proof_public_jwk
    assert proof_before["current_nonce_sha256"] == hashlib.sha256(old.pending_nonce.encode()).digest()
    assert proof_before["revoked_at"] is None and session_before["revoked_at"] is None
    assert replay_count == 0
    assert old.context.principal.idle_expires_at > case.clock.now()
    assert old.context.principal.absolute_expires_at > case.clock.now()
    await _canonical_test_finish(case)
    proof_after, session_after, replay_count = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_old),
    )
    assert proof_after == {**proof_before, "revoked_at": utc_storage(case.clock.now())}
    assert session_after == {
        **session_before, "revoked_at": utc_storage(case.clock.now()),
        "session_version": session_before["session_version"] + 1,
    }
    assert replay_count == 0
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^loopback_token_required$"):
        await _canonical_await(case.factory, case.old_canonical.service.verify_once(request))
    assert await _canonical_test_snapshot(case) == before
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1
```

The initial canonical fixture already proves successful actual DPoP/nonce rotation. This additional proof is cryptographically valid, has the current stored nonce, remains within time bounds and has an unused JTI. After retirement, `_load_loopback_proof` denies before nonce/replay writes. `verify_once` does not perform rate admission, so the entire database must remain byte-equal; no rate-table exception is allowed here.

## Task 2: Genuine old child-memory proof at the direct lower writer

**Modify future files:** the same support and integration modules. **Consumes:** original `factory`, `services`, `actions`, `old_action`, `old_local` and clock/key fixture graph; existing local passkey secret provisioned by `_old_local_surfaces`; exact custody wrappers. **Produces:** `OldChildMemoryConsumer`, one opt-in `child_memory_consumer` fixture phase and one lower-write refusal test.

- [ ] Add the following support imports (merge with existing imports, no duplicate definitions):

```python
from tuntun_contracts.actions import ChildMemoryDecisionEvidence, MemoryActionDraft, ValidatedActionProposal
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import (
    ApprovedMemory, MemoryAudience, MemoryProposalDraft, PreferenceContent,
)
from tuntun_contracts.policy import AuthContext
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryProposalService
from tuntun_core.adapters.sqlcipher.memory_repository import (
    SqlMemoryRepository, _ChildMemoryWriteProof, _insert_memory_record,
)
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier, child_memory_decision_parameters, consent_parameters,
)
from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory
from tests.fixtures.owner_lockout_custody import owner_original
```

All other names below (`dataclass`, `replace`, `uuid4`, `timedelta`, `ActionBinding`, `ProposalContext`, `ProfileCrypto`, `ApprovalEvidenceRepository`, `ApprovalEvidenceCommitments`, `canonical_mapping_bytes`, `utc_storage`, `HOUSEHOLD_ID`, `OWNER_ID`) are existing main support imports. `_canonical_local_passkey_grant` is supplied by the canonical appendix and issues the real legacy passkey grant; it accepts any exact supplied ActionBinding and does not bypass the authentication service.

- [ ] Add the complete helpers below before `LockoutCase`:

```python
@dataclass(frozen=True)
class OldChildMemoryConsumer:
    child_id: UUID
    consent_id: UUID
    memory: ApprovedMemory
    action: ValidatedActionProposal
    auth: AuthContext
    parameters: ActionParameterBindingVerifier
    created_at: str


async def _remaining_local_source(factory, actions, context):
    async with owner_original(factory) as original:
        result = await actions.sources.issue_in_uow(original, context, origin="local")
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    return result


async def _remaining_consume(factory, services, grant):
    async with owner_original(factory) as original:
        auth = await services.authentication.consume_in_uow(original, grant.grant_id, grant.binding)
        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert auth.assurance_source == "passkey" and auth.grant_id == grant.grant_id
        assert await services.authentication.require_consumed_context_in_uow(
            original, grant.grant_id, grant.binding,
        ) == auth
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    return auth


def _old_child_write(tx, old, now):
    return _insert_memory_record(
        tx, old.memory, now_text=utc_storage(now),
        child_write_proof=_ChildMemoryWriteProof(
            transaction=tx, memory=old.memory, action=old.action,
            auth=old.auth, parameters=old.parameters,
        ),
    )


async def _old_child_memory_consumer(factory, services, actions, old_action, clock, keys):
    child_id, child_session = uuid4(), uuid4()
    child_context = ProposalContext(
        household_id=HOUSEHOLD_ID, subject_id=child_id, actor_subject_id=child_id,
        session_id=child_session, turn_id=uuid4(),
    )
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = crypto.seal_display_label(HOUSEHOLD_ID, child_id, 1, "Synthetic existing child")

    def existing_child(tx):
        now = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,active,"
            "authority_generation,version,next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,1,'k2',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(child_id), str(HOUSEHOLD_ID), str(OWNER_ID), label, b"[]", now, now),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
            (str(child_session), str(HOUSEHOLD_ID), str(old_action.draft.resource_id),
             str(child_id), now, now),
        )
    await _canonical_sql(factory, existing_child, commit=True)

    # Produce real guardian consent with a real passkey grant and consumed AuthContext.
    binding = ActionBinding(
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, proposal_id=uuid4(),
        turn_id=uuid4(), idempotency_key=uuid4(), session_id=old_action.context.session_id,
        action_name="consent.grant", resource_type="consent", resource_id=child_id,
        policy_version="phase1-v1",
        parameter_commitment=actions.parameters.commit_private("action.parameters", b"{}"),
    )
    command = GrantConsent(
        subject_id=child_id, actor_id=OWNER_ID, purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        guardian_generation=1, action_binding=binding,
    )
    binding = binding.model_copy(update={"parameter_commitment": actions.parameters.commit_private(
        "action.parameters", canonical_mapping_bytes(consent_parameters(command)),
    )})
    command = command.model_copy(update={"action_binding": binding})
    consent_grant = await _canonical_local_passkey_grant(services, clock, binding)
    consent = await services.mutations.grant_consent(command, consent_grant.grant_id)
    assert consent.granted and consent.actor_id == consent.guardian_id == OWNER_ID
    assert consent.subject_id == child_id and consent.guardian_generation == 1
    assert await services.consents.require_current(
        child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, clock.now(),
    ) == consent

    approval = ApprovalEvidenceCommitments(actions.parameters)
    evidence = ApprovalEvidenceRepository(commitments=approval)
    parameters = ActionParameterBindingVerifier(
        keys.action_parameters.root_key, key_id=keys.action_parameters.key_id,
    )
    proposals = LocalMemoryProposalService(
        factory, SqlMemoryRepository(factory, clock), clock,
        approval_evidence=evidence, approval_commitments=approval,
        authentication=services.authentication,
        direct_history=DirectMemoryApprovalHistory(evidence=evidence, commitments=approval),
        decision_parameter_verifier=parameters, child_memory_consents=services.consents,
        child_authority_commitments=MemoryChildAuthorityCommitments(actions.parameters),
    )
    source = await _remaining_local_source(factory, actions, child_context)
    content = PreferenceContent(category="play", key="blocks", value="blue", strength_micros=800000)
    proposal = MemoryProposalDraft(
        proposal_id=uuid4(), schema_version="1.0", operation="create",
        household_id=HOUSEHOLD_ID, subject_id=child_id, session_id=child_session,
        turn_id=child_context.turn_id, idempotency_key=uuid4(), content=content,
        audience=MemoryAudience.GUARDIAN_CHILD, target_memory_id=None, expected_version=None,
        sensitivity=Sensitivity.PERSONAL, confidence_micros=900000,
        reason="synthetic local pending child preference",
        claim_commitment=actions.parameters.commit_private(
            "memory.claim", canonical_mapping_bytes(content.model_dump(mode="json")),
        ),
        source_receipt_ids=(source,), expires_at=clock.now() + timedelta(seconds=120),
    )
    staged_memory = await proposals.stage(proposal, child_context)
    assert staged_memory.draft == proposal and staged_memory.status == "pending"
    captured = await _canonical_sql(factory, lambda tx: tx.exec_driver_sql(
        "SELECT commitment_json FROM memory_proposal_child_authorities WHERE proposal_id=?",
        (str(proposal.proposal_id),),
    ).scalar_one())
    result_id = uuid4()
    draft = MemoryActionDraft(
        proposal_id=uuid4(), schema_version="1.0", resource_type="memory",
        resource_id=proposal.proposal_id, parameters_commitment=proposal.claim_commitment,
        uncertainty_micros=0, expires_at=clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(), action_name="memory.approve", subject_id=child_id,
        proposal_id_ref=proposal.proposal_id, expected_version=1, decision="approve",
        child_decision_evidence=ChildMemoryDecisionEvidence(
            original_kind="preference", subject_authority_generation=1,
            guardian_id=OWNER_ID, guardian_generation=1, child_consent_receipt_id=consent.id,
            proposal_authority_commitment=Commitment.model_validate_json(captured),
            result_memory_id=result_id, target_valid_until=None,
        ),
    )
    draft = MemoryActionDraft.model_validate({
        **draft.model_dump(mode="python"),
        "parameters_commitment": actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(child_memory_decision_parameters(
                draft=draft, memory_proposal=proposal, final_content=content,
            )),
        ),
    }, strict=True)
    action_context = ProposalContext(
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, actor_subject_id=OWNER_ID,
        session_id=old_action.context.session_id, turn_id=uuid4(),
    )
    action_source = await _remaining_local_source(factory, actions, action_context)
    actions.provenance.attach_local(draft, action_context, source_receipt_id=action_source, origin="local")
    staged_action = await actions.proposals.stage(draft, action_context)
    assert staged_action.validated.required_assurance == "passkey_verified"
    grant = await _canonical_local_passkey_grant(services, clock, staged_action.validated.binding)
    auth = await _remaining_consume(factory, services, grant)
    memory = ApprovedMemory(
        memory_id=result_id, household_id=HOUSEHOLD_ID, subject_id=child_id,
        content=content, audience=MemoryAudience.GUARDIAN_CHILD, sensitivity=Sensitivity.PERSONAL,
        approved_proposal_id=proposal.proposal_id, source_receipt_ids=(source,), valid_until=None,
    )
    old = OldChildMemoryConsumer(
        child_id, consent.id, memory, staged_action.validated, auth, parameters, utc_storage(clock.now()),
    )
    # Prove this exact lower-write input is accepted while authority is live.
    # Rollback prevents any durable record/history/outcome from this control.
    before = await _canonical_snapshot(factory)
    record = await _canonical_sql(factory, lambda tx: _old_child_write(tx, old, clock.now()))
    assert record.memory_id == result_id and record.subject_id == child_id
    assert await _canonical_snapshot(factory) == before
    return old
```

- [ ] Extend phase validation by adding `"child_memory_consumer"` only. Append the default field `old_child_memory: OldChildMemoryConsumer | None = None` after the canonical appendix's defaulted `canonical_consumers` field on `LockoutCase`. Do not route this phase through `_old_prepared_surface` or the extra canonical-login phase.

Immediately before `clock.advance(1)` and retirement snapshot capture, after the canonical appendix's optional setup block, add:

```python
        old_child_memory = None
        if phase == "child_memory_consumer":
            old_child_memory = await _canonical_await(factory, _old_child_memory_consumer(
                factory, services, actions, old_action, clock, keys,
            ))
```

Append `old_child_memory=old_child_memory` to the fixture's `LockoutCase(...)` yield. Thus the actual consent, proposal, grant and consumed time all precede snapshot/factor freeze. No old authority is inserted or widened after reservation.

- [ ] Add `_old_child_write` to the integration module's imports from `tests.owner_lockout_support`, then append this complete test:

```python
@pytest.mark.parametrize("lockout_case", ["child_memory_consumer"], indirect=True)
async def test_direct_child_memory_writer_denies_retired_old_owner_proof(lockout_case):
    case, old = lockout_case, lockout_case.old_child_memory
    assert old is not None and old.created_at < utc_storage(case.clock.now())
    assert old.auth.subject_id == OWNER_ID and old.auth.binding == old.action.binding
    assert old.auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
    assert old.auth.assurance_source == "passkey"
    before = await _canonical_test_snapshot(case)

    def read_authority(tx):
        grant = dict(tx.exec_driver_sql(
            "SELECT * FROM authentication_grants WHERE id=?", (str(old.auth.grant_id),),
        ).mappings().one())
        action = dict(tx.exec_driver_sql(
            "SELECT * FROM action_proposals WHERE id=?", (str(old.action.binding.proposal_id),),
        ).mappings().one())
        return grant, action

    grant_before, action_before = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_authority),
    )
    assert grant_before["consumed_at"] == old.created_at and grant_before["revoked_at"] is None
    assert action_before["status"] == "pending" and action_before["authority_retired_at"] is None
    assert old.action.draft.expires_at > case.clock.now()
    # Same valid lower proof remains accepted immediately before actual retirement.
    result = await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: _old_child_write(tx, old, case.clock.now()),
    ))
    assert result.memory_id == old.memory.memory_id
    assert await _canonical_test_snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    grant_after, action_after = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_authority),
    )
    now_text = utc_storage(case.clock.now())
    assert grant_after == {**grant_before, "revoked_at": now_text}
    assert action_after == {**action_before, "authority_retired_at": now_text}
    after_finish = await _canonical_test_snapshot(case)
    for table in (
        "subjects", "current_owner_authority", "consent_receipts", "memory_proposals",
        "memory_records", "memory_proposal_child_authorities", "memory_record_child_authorities",
        "memory_approval_request_evidence", "memory_approval_event_evidence",
    ):
        assert after_finish[table] == before[table]

    def denied(tx):
        # Deliberately call the lower writer with the authentic old action/auth
        # and a proof bound to this exact transaction. No earlier live loader
        # can mask a missing direct SQL retirement guard.
        with pytest.raises(PermissionError, match="^child memory mutation requires action-backed approval$"):
            _old_child_write(tx, old, case.clock.now())

    await _canonical_await(case.factory, _canonical_sql(case.factory, denied))
    assert await _canonical_test_snapshot(case) == after_finish
    assert after_finish["owner_lockout_login_evidence"] == after_finish["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1
```

Both direct SQL retirement columns must exist in the actual lower-write predicate per the main plan. This case checks their combined real retirement outcome; it does not claim independent mutation testing of each conjunct or restore one column to live to isolate the other. The pre-retirement rolled-back insert proves the test did not merely fail on missing child proof, wrong binding, absent proposal, expired context or fabricated grant. It intentionally does not invoke the earlier action/consumed-grant loaders after retirement, because those would mask the lower boundary.

## Finite RED/GREEN and handoff

- [ ] ROOT preflights and independently adopts the shared custody appendix and the coherent main connected slice, plus the canonical appendix's corrected custody integration. Missing prerequisites are not a test RED.
- [ ] Stage these exact test/support changes with the other connected RED tests before their guarded production implementation. Preserve any observed target failures. The direct child case's target on a retirement-capable writer with the old lower SQL is `DID NOT RAISE` at the direct call. The proof case verifies existing composed denial and may already pass once the writer correctly retires sessions/proofs; do not manufacture a RED by weakening it or force every regression to fail individually.
- [ ] Apply only already-approved main production guards/writer, not changes invented by this appendix. Run the exact finite two-node group below under ROOT's existing 180-second guarded child runner, no-cache policy, unique temp directory and disk guard. All workers use the shared ten-second tracked wait/settlement and actual-original custody.
- [ ] Inspect complete output, actual source diff and exact before-teardown assertions. Independently review changes and record hashes/terminal evidence. No Git commit or broad-suite run.

Exact pytest selection inside ROOT's existing bounded wrapper:

```sh
.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$tuntun_task_tmp" \
  tests/integration/storage/test_owner_lockout_transaction.py::test_retired_old_loopback_proof_denies_without_nonce_or_replay_write \
  tests/integration/storage/test_owner_lockout_transaction.py::test_direct_child_memory_writer_denies_retired_old_owner_proof
```

Expected final result: exactly two cases pass with no excluded case, actual child process exit, no unresolved custody and no live network/native authentication. These are internal offline consumer contracts only. Any environment/setup/custody failure remains a failure to diagnose, not evidence that retirement correctly denied authority.

## Source self-review

The existing `_load_loopback_proof` filters both proof/session tombstones before writes and raises exactly `loopback_token_required`; DPoP has no rate admission. The lower memory writer validates its proof before insertion and directly joins the old pending action, consumed grant and pending child proposal; the main plan adds the two retirement filters at that exact join. The child fixture uses real consent mutation/verification, authenticated memory authority production, authentic local action sources/staging and real grant consumption. Existing synthetic profile state is explicitly not an enrollment claim. All state is created before snapshot freeze; lower-write positives roll back; final negatives require full-database equality. Shared custody is a hard dependency, not reimplemented here. This plan was written using writing-plans; no implementation or runtime success is claimed.
