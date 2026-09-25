# Direct non-child memory decision evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans after root source/lane release, with superpowers:test-driven-development and superpowers:verification-before-completion. Steps use checkbox syntax.

**Goal:** Authenticate the retained direct memory decision API's actual consumed grant and atomically persist its truthful no-action-ID historical decision.

**Architecture:** Keep `LocalMemoryProposalService.decide(command, auth)` and its one owned UoW. Split read-only source admission from the mutation callback so the real consumed-context verifier can run between them; recheck the captured source before mutation. A new synchronous semantic writer authenticates the underlying request and writes `direct_memory_decision` in the source transition transaction.

**Tech Stack:** Existing Python 3.12, exact contracts, real LocalAuthenticationService, accepted evidence port/signer/storage, pytest and private SQLCipher. No new dependencies/schema.

ROOT DESIGN ACCEPTANCE 2026-09-22: brief main-read1de063 and complete independent
review22b765 accepted. No blocking design defect; review's concrete proof conditions
below are binding. This is NOT a source/SQL release. Task4 is now accepted;
fresh six-path baselines and accepted child-writer handoff remain required.

## Global Constraints

ROOT INTEGRITY CORRECTION 2026-09-22: interim source inspection73e80e/ede710
found expired transitions bypassed the semantic history call and therefore selected
format1 request/event integrity. Global fail-closed format1 rules apply to expiry
too. Existing ApprovalEventEvidencePort already provides require_initial_request_in_uow,
and repository81a751 authenticates request plus both event slots, requiring no prior
decision/closure. Refine the EXISTING approval_evidence dependency annotation from
ApprovalRequestEvidencePort to ApprovalEventEvidencePort; use the same real repository,
no new collaborator/default/source path or frozen API change. After the real consumed
grant check and returned-context validation, await this existing initial request read
in the SAME UoW with exact memory key/household captured by admission, then run the
existing persist re-admission/full-row equality. That final check follows both awaits.
Genuine real expired missing-request/bad-MAC/opposite-closure regressions must fail
before this fix and pass after, with exact rollback; canonical format0 expiry still
succeeds without history, and valid expired requests create no decision/closure.
No new grant expiry/freshness policy. Root delegates this small internal correction
under user authority; author must record all handles/results and include it in
final review packet. This supersedes the earlier recipe only by adding that read.

- DESIGN ONLY; no source/test/import/collection/SQL authorization. Root must release exact beforecopies and sole SQL lane after current Task4 and child writer shared graph freezes. Do not consume a changing action_memory.py or its fixture imports.
- `owner-approval-history-next-boundaries.md` is controlling; the historical unresolved-direct-provenance note is superseded. Signed cause `direct_memory_decision`, distinct original grant and review times, and nullable deciding action are already adopted/frozen.
- Preserve current public signature, non-child/active/source/version/parameter/assurance checks, source transition semantics and factory ownership. Do not invent a stored action, relabel memory ID as an action, reconsume, open nested scopes, or add grant-age/expiry-after-consumption policy.
- The actual real verifier must validate a persisted consumed grant and current subject authority in the exact existing UoW. Exact reconstructed returned context must equal exact reconstructed supplied context. No always-success verifier or optional/default dependency.
- Grant consumption may predate request creation. Require grant_consumed_at <= reviewed_at, and review inside the signed request interval for human decisions. Do not require grant time >= request.created_at or current-clock freshness.
- Elapsed expiry keeps the existing expired source transition but writes **no human decision** and no invented closure. Direct repeat after terminal source remains denied; no new replay API.
- Canonical format0 remains unbackfilled; format1 missing/malformed/cross-bound/conflicting evidence fails the whole owned transaction. Existing first event and byte-identical replay rules remain intact.
- Current direct subject is request target/actor; child review is different and remains in its separately planned writer. Do not change child authority or replace its guardian-specific semantics.
- No public fields/routes, policy, retention, decryption, provider, real systems, installation/network/Git operations. Apply_patch only after source release; no edits during consuming runs.

## Exact six-path manifest and constructor fallout

Create:

1. `apps/core/src/tuntun_core/services/memory/direct_approval_history.py` — direct-only semantic protocol/writer; independent of the separately frozen child module.
2. `tests/unit/memory/test_direct_approval_history.py` — pure actual-signer semantic tests.
3. `tests/integration/memory/test_direct_memory_approval_history.py` — focused real direct-auth/history/atomicity proof, reusing stable existing memory fixtures.

Modify:

4. `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py` — required real authentication and direct history dependencies; two-stage read/check/mutate within original decide UoW.
5. `apps/core/src/tuntun_core/bootstrap/action_memory.py` — inject actual identity authentication and same-key history signer/repository. Preserve the child writer's later accepted baseline, not this pre-child version.
6. `tests/integration/memory/test_sql_memory.py` — actual constructor helper and direct positive auth fixtures; preserve unrelated lower repository `_auth` tests and negative inputs.

Exactly two current constructor sites: production `action_memory.py:677`, test helper `_proposal_service` in `test_sql_memory.py:101–114`. All test helper calls are in that module except imports by `tests/integration/storage/test_owner_approval_evidence_producers.py:61–70`; that importing test must be run unchanged. Child/runtime integrations build the production constructor, not another direct fixture. No constructor addition/default is necessary. Recheck `rg 'LocalMemoryProposalService\(' apps/core/src tests` on release; a new site requires named ownership before editing.

## Interfaces and exact producer sequence

Add mandatory keyword parameters to LocalMemoryProposalService:

```python
authentication: LocalAuthenticationService,
direct_history: DirectMemoryApprovalHistoryPort,
```

Reject a non-exact LocalAuthenticationService in constructor, matching the child service's real-auth rule; retain all existing staging and optional parameter/child dependencies unchanged. Do not replace real authentication with a newly invented auth Protocol. The only new service-owned port is semantic history:

```python
class DirectMemoryApprovalHistoryPort(Protocol):
    def record_direct_memory_decision_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey,
        household_id: UUID, decision: Literal["approved", "rejected"],
        actor_subject_id: UUID, reviewed_at: datetime,
        grant_consumed_at: datetime, grant_id: UUID,
    ) -> None: ...

class DirectMemoryApprovalHistory:
    def __init__(self, *, evidence: ApprovalEventEvidencePort,
                 commitments: ApprovalEvidenceCommitments) -> None:
        if type(commitments) is not ApprovalEvidenceCommitments:
            raise TypeError("exact approval commitments required")
        self._evidence, self._commitments = evidence, commitments
```

Validate exact key/memory namespace, household/actor/grant UUID, approved/rejected exact string, exact aware-zero-offset datetime and consumed<=review before any port call; revalidate frozen input via __post_init__. Use the current public dataclass validation pattern, not private frozen helpers. Read authenticated request through existing `require_existing_request_in_tx`; canonical None means no write. Otherwise require exact revalidated ApprovalRequestEvidence, key/household equality, `actor_subject_id == request.target_subject_id`, and `request.created_at <= reviewed_at < request.expires_at`. No grant lower bound relative to creation. Then:

```python
self._evidence.put_decision_in_tx(tx, ApprovalDecisionEvidence(
    key=key, household_id=household_id,
    request_commitment=self._commitments.seal_request(request).commitment,
    decision=decision, cause="direct_memory_decision", actor_subject_id=actor_subject_id,
    reviewed_at=reviewed_at, grant_consumed_at=grant_consumed_at, grant_id=grant_id,
    decision_action_id=None, claim_id=None, receipt_id=None, enrollment_id=None,
))
```

Existing port/storage supports this without changes. It accepts decided source status, authenticates both event slots, validates chronology/target actor and preserves immutable exact replay. No uncalled legacy-proof path or commitment input from the producer.

### Same-UoW restructuring of decide

- [ ] Revalidate exact input types before opening UoW using `DecideMemoryProposal.model_validate(command.model_dump(mode="python"), strict=True)` and equivalent AuthContext reconstruction. Reject any reconstruction mismatch and rebind command/auth to those reconstructed values before defining callbacks. Bypassed `model_copy` fields/nested binding must not survive or normalize into authority. Use only immutable reconstructed locals across awaits, never caller-owned originals. The returned real context must likewise be exact, reconstructed and equal to reconstructed supplied auth.
- [ ] Extract the existing decision callback's pre-time admission into a nested read-only `admit(tx) -> dict[str, object]`: original `_proposal_row`, exact draft parsing, active/non-child subject and target, absent child authority, pending status, `_decision_action_name`, `_decision_parameter_commitment`, `_require_elevated_memory_auth`, and exact expected version checks. Return the existing primitive row dictionary, not a callable or live SQL row. Do not load a new body or loosen the current parser.
- [ ] Use this exact orchestration in the existing factory context:

```python
async with self._uow_factory() as uow:
    captured = await uow.run_sync(admit)
    if auth.grant_id is None:
        raise PermissionError("auth_grant_required")
    returned = await self._authentication.require_consumed_context_in_uow(
        cast(IdentityUnitOfWork, uow), auth.grant_id, auth.binding
    )
    if type(returned) is not AuthContext:
        raise PermissionError("memory consumed grant mismatch")
    exact_auth = AuthContext.model_validate(returned.model_dump(mode="python"), strict=True)
    if exact_auth != auth:
        raise PermissionError("memory consumed grant mismatch")
    proposal = await uow.run_sync(persist)
    await uow.commit()
return proposal
```

- [ ] `persist` calls `admit(tx)` again and requires its full row equal captured before any mutation. Repeating current source/subject checks closes the await boundary without a new freshness policy. Reconstruct its draft from that row. Sample the existing transition `now = self._clock.now()` **here**, after the actual grant check. Expired branch uses existing `_update_proposal_status(... exact_auth, "expired", utc_storage(now))` and returns with no history call. Reject updates status then records rejected. Approve/edit/create/replace/delete calls existing `_apply_approved_memory_decision`, updates approved status, then records approved. Each record uses the same tx and original exact_auth fields:

```python
self._direct_history.record_direct_memory_decision_in_tx(
    tx, key=ApprovalRequestKey("memory", command.proposal_id, command.expected_version),
    household_id=draft.household_id, decision=decision,
    actor_subject_id=cast(UUID, exact_auth.subject_id), reviewed_at=now,
    grant_consumed_at=exact_auth.consumed_at, grant_id=cast(UUID, exact_auth.grant_id),
)
```

The casts follow the existing elevated-subject/grant admission, not substitutes for it. No commit/rollback inside callback or semantic writer; existing async UoW exit rolls back on any failure/cancellation.

## Real fixture migration (do not convert negative/lower-layer tests)

`test_sql_memory.memory_database` creates migrated private SQLCipher and two active adult subjects. `_uow_factory` returns real AsyncUnitOfWorkFactory; current `_auth` merely constructs random grant UUIDs with no stored authentication. These contexts must cease to pass direct positive admission. `_auth` also serves lower memory repository and deliberate denial tests, so do **not** globally make it seed grants or change its sync signature.

- [ ] `_proposal_service` constructs exact LocalAuthenticationService with the same factory and clock, ActionBindingVerifier, `_decision_verifier()`, and existing RECEIPT_ROOT/RECEIPT_KEY_ID/ACTION_PARAMETER_ROOT/ACTION_PARAMETER_KEY_ID. Those are canonical synthetic fixture keys; no installed credentials. Inject DirectMemoryApprovalHistory using the helper's existing exact approval repository/signer, preserving one repository object. No extra factory.
- [ ] Add an explicit asynchronous `_consumed_direct_auth(service, candidate)` for direct positive callsites. For confirmed contexts, this is a complete real protocol, not credential-boundary SQL seeding:

```python
async def _consumed_direct_auth(service, candidate):
    authentication = service._authentication
    assert candidate.subject_id is not None
    assert candidate.assurance is AssuranceLevel.CONFIRMED
    challenge = await authentication.start(AuthenticationRequest(
        subject_id=candidate.subject_id, binding=candidate.binding,
        requested_assurance=AssuranceLevel.CONFIRMED,
    ))
    grant = await authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id, response="CONFIRM",
        occurred_at=service._clock.now(),
    ))
    async with service._uow_factory() as uow:
        context = await authentication.consume_in_uow(
            cast(IdentityUnitOfWork, uow), grant.grant_id, candidate.binding
        )
        await uow.commit()
    return context
```

Consumption is a separate fixture preparation transaction matching the existing direct API's required already-consumed context, not a new transaction inside decide. Direct decision failure rolls back source/event, **not this previously committed consumption**. Preserve this distinction in every rollback assertion.

- [ ] Change only positive `service.decide` calls (including `_approve_expiry_test_draft`, create/replace/delete, reject/edit, expiry and identity-gate baseline) to await this helper. Keep malformed/unknown/child/unauthorized negative calls testing their actual branch. If a negative must reach a later parameter/target check, prepare a legitimate consumed context first and mutate only that case's intended dimension. No broadened optional verifier to preserve synthetic success.
- [ ] New focused module owns its factory in `try/finally: await factory.aclose()`. Existing helper-created factories must be closed in affected async tests or tracked by a failure-safe async fixture in the owned test module; do not discover private executor/process handles or change production lifecycle. Existing imported producer fixture must retain working setup and cleanup.

Production injection in the sole constructor:

```python
authentication=cast(LocalAuthenticationService, identity_services.authentication),
direct_history=DirectMemoryApprovalHistory(
    evidence=approval_evidence, commitments=approval_commitments
),
```

Within the new owned integration test, add an actual production-composition
witness that the service's authentication is the identical identity authentication
instance and that direct history uses the identical existing approval repository/
signer, while the accepted child history injection remains. Reuse existing
production fixture if needed; do not expand the six-path manifest or edit it.

## Tests-first implementation / authentic RED

- [ ] Pure semantic callable RED: actual new method minimal NotImplementedError scaffold, real evidence signer and `tests.unit.actions.test_approval_evidence.memory()` fixture, strict scripted storage. Missing module/import/constructor errors do not count.
- [ ] Connected first RED on current production: use existing test memory fixture/service, stage a real proposal, call current decide with `_auth`'s nonexistent grant and require denial. Current implementation instead succeeds; this is the missing consumed-auth behavior. A separate real confirmed/consumed grant positive test expects one signed memory event and currently finds zero. Capture each actual result before implementation.
- [ ] For that pre-injection real-grant RED, independently construct the actual LocalAuthenticationService against the same existing factory, or add only the mandatory-constructor scaffold first. Do not call a nonexistent service._authentication field and count AttributeError/constructor failure as behavioral RED.
- [ ] After source implementation, require both GREEN and full compatibility; preserve earlier source checks rather than accepting arbitrary failure as proof.

Focused positive code outline using existing named helpers (import them explicitly from the owned stable test_sql_memory module):

```python
@pytest.mark.asyncio
async def test_direct_decision_has_real_grant_and_no_action_row(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _proposal_service(factory, SqlMemoryRepository(factory, clock), clock)
    try:
        draft = _draft()
        candidate = _auth("memory.approve", proposal_id=draft.proposal_id)
        auth = await _consumed_direct_auth(service, candidate)
        clock.current += timedelta(seconds=1)
        await service.stage(draft, _context())
        clock.current += timedelta(seconds=1)
        result = await service.decide(DecideMemoryProposal(
            proposal_id=draft.proposal_id, decision="approve", edited_content=None,
            expected_version=1,
        ), auth)
        assert result.status == "approved"
        with memory_database.engine.connect() as tx:
            assert tx.exec_driver_sql("SELECT count(*) FROM action_proposals").scalar_one() == 0
            row = tx.exec_driver_sql(
                "SELECT payload,key_id,mac FROM memory_approval_event_evidence "
                "WHERE request_id=? AND record_kind='decision'", (str(draft.proposal_id),)
            ).one()
        signer = ApprovalEvidenceCommitments(
            PrivateCommitmentService(task1_test_identity_keys().action_parameters)
        )
        decision = signer.open_decision(SealedApprovalEvidence(
            row[0], CommitmentValue("HMAC-SHA-256", row[1], row[2])
        ))
        assert decision.cause == "direct_memory_decision"
        assert decision.decision_action_id is decision.claim_id is decision.receipt_id is None
        assert decision.enrollment_id is None
        assert decision.grant_id == auth.grant_id
        assert decision.grant_consumed_at == auth.consumed_at < decision.reviewed_at
        assert decision.reviewed_at == clock.now()
    finally:
        await factory.aclose()
```

This specifically proves grant-before-request acceptance (grant at NOW, request at NOW+1, review at NOW+2) without an action row. Add a second case advancing beyond original grant expiry **after consumption** while remaining inside a longer valid request interval; real require_consumed_context has no new freshness check and must remain authoritative.

## Complete behavioral matrix

- [ ] Real direct approve/reject/edit_approve; create/replace/delete approved transitions; exact source request version distinct from replacement memory version. Open both request and decision using actual signer; compare request commitment, source decided_at/by/grant, all fixed null IDs and actor==target.
- [ ] Missing grant, stored unconsumed grant, grant/binding mismatch, changed generation/revoked subject, supplied assurance/source/time mismatch, forged model_copy command or nested binding, and malformed verifier return fail without source/event mutation. Instrument actual consumed verifier to assert same UoW identity and zero consume calls inside decide; no auth stub.
- [ ] Across await: wrap real verifier, after original validation perform a legal source alteration inside same UoW and return exact context. Final full-row/current-authority check must reject before mutation; rollback restores original rows. Test cancellation at this await with finally-owned task/waiter and actual exit, not worker-thrown cancellation.
- [ ] At/equal-after request expiry: real valid consumed context produces existing expired source transition, no decision/closure event, no memory result. Even expiry must not admit nonexistent/unconsumed context. Review-before-create for human events denied; grant-before-create positive retained.
- [ ] Canonical format0 decision succeeds without backfill. Marker1 missing/bad MAC/other real request envelope/source drift/opposite closure rejects with full rollback. Never disable FK/triggers or infer orphan success.
- [ ] Event insert failure (sentinel RuntimeError) after observing actual approved/rejected source write and memory result modification: compare complete pre/post rows in memory_proposals, memory_records, memory child-authority tables, both memory evidence tables, authentication_grants and challenges. The previously consumed grant is unchanged, not reset to unconsumed. Include replacement/deletion restoration and reject's no-result branch. Remove SQL listener in finally.
- [ ] Actual task cancellation after persist callback has inserted source/result/event but before commit: wrap real AsyncUnitOfWork.run_sync, await original and pause only after querying exact proposal event through the original method (avoid recursion). Cancel/join owning task with timeout/early-failure handling; assert full rollback and unchanged committed grant. No thread-raised CancelledError or ContextVar patch.
- [ ] Direct terminal retry still fails pending-source admission and leaves original bytes/status unchanged, with both original and a distinct legitimate consumed grant. Do not consume or overwrite on retry. Semantic identical-original-facts replay is idempotent through the actual repository; changed grant/review/decision conflicts. No misleading promise of successful direct receipt replay (there is no direct receipt).
- [ ] Child `decide_in_uow` remains separate and unchanged; run its complete integration module after child writer acceptance. Direct child-denial tests must still fail before body/result mutation.

## Gates / freeze

Sequential after all six owned paths and their accepted dependencies are frozen and root grants lane; no concurrent child author or Task4 source imports:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/memory/test_direct_approval_history.py -q --tb=short
.venv/bin/python -m pytest tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py -q --tb=short
.venv/bin/python -m pytest tests/integration/memory/test_child_memory_decisions.py tests/integration/storage/test_owner_approval_evidence_producers.py tests/integration/storage/test_owner_memory_mutations.py tests/contract/test_dependency_direction.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/memory/test_direct_approval_history.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/memory/test_direct_approval_history.py tests/integration/memory/test_direct_memory_approval_history.py tests/integration/memory/test_sql_memory.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-direct-memory-history-mypy apps/core/src/tuntun_core/services/memory/direct_approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/bootstrap/action_memory.py
```

Record exact RED/GREEN provenance, complete outputs/counts/warnings, all terminal handles, six final hashes/beforecopy preservation and fixture limitations in `owner-approval-direct-memory-event-report.md`. Root independently reviews spec/quality and runs fresh integration before acceptance. No commits or source release inferred from this brief.

## Concrete risks / unresolved contract status

No missing signed field or storage API remains. Real authentication.start/verify/consume works with a memory-bound ActionBinding and does not require a persisted action; consumed-context reads validate that original binding and current subject without imposing fresh expiry. The literal original memory ID remains binding.proposal_id, **not** decision_action_id.

Fixture fallout is concentrated but nontrivial: `_auth` is shared with lower repository/negative tests; only direct positives migrate to real grants. The producer suite imports `_proposal_service`, so its graph must remain stable and its full gate is mandatory. Preserve child author's future action_memory changes via a fresh beforecopy handoff. Exact cleanup must close every new factory without assuming old engine disposal closes worker resources. None is a product approval blocker. Subject/child-consent/profile closure writers remain required separate work. No source/test edits, imports, tests or SQL were performed drafting this document.
