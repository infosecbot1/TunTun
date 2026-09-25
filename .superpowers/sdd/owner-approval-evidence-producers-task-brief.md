# Approval called request producers — Task2C implementation brief

STATUS: SOURCE-AUTHORIZED to owner_privacy_read_spec_plan. Pure Task2A and schema
Task2B are independently reviewed, root-verified and accepted source/offline.
Read the entire brief first at dispatch. This is the
remainder of Task2 in docs/superpowers/plans/2026-09-21-owner-approval-read.md:
called same-transaction request producers and real composition, not a pure helper.

## Exact planned ownership

Create:
- apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
- apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py
- tests/integration/storage/test_owner_approval_evidence_producers.py

Modify:
- apps/core/src/tuntun_core/services/actions/validator.py
- apps/core/src/tuntun_core/services/actions/proposals.py
- apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
- apps/core/src/tuntun_core/bootstrap/action_memory.py
- apps/core/src/tuntun_core/bootstrap/container.py (only if an actual required
  construction change exists; do not touch merely to fill this manifest)
- tests/integration/actions/test_action_repository.py
- tests/integration/actions/test_external_execution.py
- tests/integration/memory/test_sql_memory.py
- tests/security/test_action_proposal_boundary.py

All9 existing files have exact pre-approval beforecopies under
.superpowers/sdd/owner-approval-read-before/. Do not overwrite them.
Pure Task2A source/test and schemaTask2B migration/tests remain frozen dependencies;
no changes to accepted display12 or other source/tests. If a concrete additional
constructor requires another file, report exact site to root before editing.

Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
apply_patch edits; existingvenv/SQLCipher and private synthetic fixtures only.
No Git/install/download/network/listener/browser/credentials/realDB/Keychain/
VPN/Reachy/providers/native/process scans. No endpoint/installed/release claim.
No new authority, private-body GET, retention/archive, schema or dependency.
Keep all existing source/draft/consent/current-generation checks and atomic owners.

## Required repository/storage behavior

## Repository and same-transaction calls

`ApprovalEvidenceRepository(*, commitments: ApprovalEvidenceCommitments)` exposes synchronous `put_request_in_tx(tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence)->None`, `put_decision_in_tx(tx: UnitOfWorkProtocol, value: ApprovalDecisionEvidence)->None`, `put_closure_in_tx(tx: UnitOfWorkProtocol, value: ApprovalClosureEvidence)->None`; corresponding `put_*_in_uow(uow: AsyncUnitOfWorkProtocol, value)->None` perform exactly one run_sync call. No factory argument or nested transaction/commit. `load_request_data_in_tx(tx, key)->tuple[bytes,str,str]|None` and async `load_request_data_in_uow(uow,key)` return only payload/key-id/base64-MAC primitives; reconstruct/open outside the worker. Do not return custom evidence models through run_sync.

Request insertion verifies parent metadata and marker, inserts sealed evidence, then sets parent approval_evidence_format=1 in that **same** transaction. Parent source insertion begins with default0; its existing UoW remains uncommitted until evidence+marker succeed. Identical retry opens/verifies existing evidence; a conflicting payload fails. Marker1 without exact evidence fails. Marker0 with existing evidence is contradictory, not legacy. For a preexisting legacy row, verify only the explicitly supported legacy behavior and return existing operation without retrospective signing; the new read may remain unavailable. Failures must roll back, not commit marker0 new requests.

Events require marker1 and verified owning request commitment; insert-only decision slot permits one approved **or** rejected decision, never both. Identical retries return; different first-decision identity fails. Closure has its own immutable slot; an existing accepted decision is not replaced. Invalidation hooks write only for their exact affected pending request set, including the actor-generation hook whose source status remains pending. Repeated/no-op invalidation preserves an existing first closure and does not mint a new event. No restrictive FK to grant/claim/receipt/actor or target support rows.

`ActionValidator.validate_with_approval_facts(draft: object, context: object)->ValidatedApprovalFacts` contains the current validate algorithm and single registry.get lookup; existing validate returns `.validated`. `ActionRule` already is a frozen dataclass with frozenset profile classes (`action_registry.py:26–35`). `ActionProposalService.stage_in_uow` uses this wrapper once, retains existing validation/provenance/current-subject checks, inserts candidate at its current new-row branch (`proposals.py:311–365`), and awaits put_request_in_uow before its existing audit/return. Use candidate.created_at/expires_at, not another clock sample. Its idempotent existing-row branch checks marker/evidence without signing today's rule onto history.

`LocalMemoryProposalService.stage_in_uow` calls put_request_in_tx from its existing `stage_in_tx`, immediately after actual INSERT and child-authority insert (`local_memory.py:206–275`). Use the captured now and exact draft/context. Its expired-without-insert return creates no evidence. Inject repository at actual `apps/core/src/tuntun_core/bootstrap/action_memory.py` construction for ActionProposalService and LocalMemoryProposalService; Task3 injects a repository into ActionMutationCoordinator and the real invalidation owners. Identity composition precedes action_memory: construct separate stateless repositories in the existing identity builders and action_memory builder from the same exact keys.action_parameters material. Do not require the later action_memory repository to exist during identity construction. Every repository has the same canonical signing purpose/key ID/root and no private factory/transaction state; existing factory ownership is unchanged.



Root clarification: use the service port and explicit pure-service injection below,
not a concrete SQL adapter import from services. This supersedes any implication
that service constructors can directly import ApprovalEvidenceRepository.
The existing tests/contract/test_dependency_direction.py enforces this layering.

For this called-request gate, implement request insertion/load/retry verification;
event insertion methods belong to Task3's actual event-writer gate. Do not build
an uncalled complete-history verifier here. Schema decision/closure slots remain
available for those already planned consumers.

## Adopted source-checked port/call-site contract

# Task2C staging port clarification

Recommendation: one new service-owned Protocol module, plus explicit injection of the existing pure commitment service. No service import (including TYPE_CHECKING) of the SQL repository. No transaction owner or class refactor.

## Exact shared interface

New `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py`:

```python
from typing import Protocol
from uuid import UUID
from tuntun_core.services.actions.approval_evidence import (
    ApprovalRequestEvidence, ApprovalRequestKey,
)
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol, UnitOfWorkProtocol,
)

class ApprovalRequestEvidencePort(Protocol):
    def put_request_in_tx(
        self, tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence,
    ) -> None: ...

    async def put_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalRequestEvidence,
    ) -> None: ...

    def require_existing_request_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ApprovalRequestEvidence | None: ...

    async def require_existing_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ApprovalRequestEvidence | None: ...
```

Both constructors receive mandatory keyword `approval_evidence: ApprovalRequestEvidencePort` and `approval_commitments: ApprovalEvidenceCommitments`. The second is a permitted service-layer concrete pure dependency, not an adapter. Bootstrap constructs one real pure service from `keys.action_parameters`, supplies it to both staging services and the concrete repository. Call its public `commit_memory_draft(draft)` directly; do not expose/extract the repository's signer or private key. No extra HMAC Protocol is necessary.

The added `require_existing_*` methods are read-only and never sign, insert, mark or repair. Their contract:

- Require an exact existing parent for namespace/ID/version/household. Missing parent, unknown marker, malformed parent metadata or inconsistent evidence fails closed.
- Marker0 and no request evidence: return None (explicit legacy); marker0 plus evidence: fail.
- Marker1: require exactly one sealed request, authenticate with the real current-key pure opener, and match its key/household and every corresponding retained immutable parent scalar. Return the verified original request, never evidence rebuilt from today's rule.
- Marker1 with missing/bad evidence fails. Do not silently downgrade it to legacy.
- The async method's single run_sync returns only a primitive parent/evidence snapshot; authenticate/reconstruct/check outside that worker callback before returning the typed request. Do not implement it by returning the synchronous method's dataclass through run_sync.
- The synchronous method can authenticate inside the existing memory callback; its dataclass remains callback-local. Share a private primitive loader and pure checker between the methods, not a nested UoW.

## Exact called staging changes

`services/actions/proposals.py:310–359`: replace the one `validate` call with `facts = validate_with_approval_facts(draft, context); validated = facts.validated`. Keep the existing provenance check, exact source check, current-subject lookup, captured `generation`, captured `now`, expiry rejection and candidate construction unchanged. Facts must hold the same single registry lookup/rule used for validation; do not call registry again for evidence.

New-row branch immediately after `await uow.action_proposals.insert(candidate)`, before staged audit/return: build the closed request from candidate plus exact validated draft/facts, using **candidate.subject_authority_generation**, candidate.created_at/expires_at, separate actor/target and exact optional resource. For memory.propose use public full-draft commitment helper on its exact nested draft after scope checks. Await `put_request_in_uow(uow, request)` in that same caller-owned UoW. Repository signs/inserts and updates source marker atomically; no commit in the port.

Existing branch at `proposals.py:349–355`: retain `_open_persisted` and `_same_retry` as-is (the latter at455–486 verifies existing validated content and provenance/generation). After that succeeds, call `require_existing_request_in_uow` with the **existing** row's key/household. If returned, compare its closed draft-derived metadata to `loaded.validated` plus existing provenance/generation/created/deadline; use the original signed policy digest/risk, not facts.rule from this invocation. In particular verify separate target, exact memory reference/intention and full-draft HMAC if applicable. Do not call `put_request*` or seal on retry. Current validation may still reject a retry after a policy change under existing behavior; this proposal does not relax it or retrofit historical policy.

`adapters/sqlcipher/local_memory.py:139–277`: keep existing exact draft/context/current-profile/child-authority checks and captured now. Use the same mandatory shared Protocol here although this class happens to be an adapter. Compute needed pure draft commitment from the exact validated draft/context without signer extraction (once per invocation is sufficient).

Within existing `stage_in_tx`, after `_proposal_row_by_idempotency` and all existing draft/context/child-authority retry checks (`206–229`), call synchronous `require_existing_request_in_tx`. If returned, compare its exact memory metadata, **stored** created_at, draft deadline and full-draft commitment to the already opened existing draft/context. Never substitute current now for historical creation. None means supported unmodified legacy, not an instruction to backfill. Return the original MemoryProposal as today.

Keep expired-without-insert branch (`233–234`) evidence-free. New-row branch: after actual INSERT and optional `_insert_child_proposal_authority` (`243–275`), build exact underlying-memory request using captured now/draft/context; call `put_request_in_tx` before returning pending. It is inside the same callback/transaction, not another run_sync. Failure propagates so caller rolls back parent, child authority, evidence and marker together.

## Why this is the minimal seam

`ActionProposalUnitOfWork` already structurally extends `AsyncUnitOfWorkProtocol` (`proposals.py:96–103`), so no concrete UoW import or extension is needed. Existing transaction protocols (`services/transactions/protocols.py:13–40`) provide execute/run_sync and caller-owned commit/rollback. Existing pure service exposes the exact memory helper publicly; no adapter dependency is needed to access it.

The two added retry methods centralize source-marker/evidence integrity without adding a legacy proof adapter. Caller-specific body/draft-derived equality remains in the already-authorized staging path, not GET. Legacy retries preserve existing authority and return behavior but acquire no new evidence, read availability or historical assurance. Reference lookup/retained decision/history verification remains outside this staging port.

Read-only clarification only: no source/test changes or test runs. Narrow inspection covered actual action staging/retry, actual LocalMemoryProposalService staging, transaction protocols and the frozen pure API; no new authority, execution path or private-body read route proposed.


## Exact producer mapping and provenance

Use the accepted exact pure dataclasses and public approval_rule_digest. Extend
ActionValidator with validate_with_approval_facts(draft,context) containing its
existing algorithm and one registry.get result. Old validate delegates to that
method and returns .validated. The stronger assurance case is EXACT existing
proposal_assurance(rule,draft), not an arbitrary claimed floor. Do not replace
existing attestation/source authorization with signed display facts.

Action request uses namespaceaction/version1, exact candidate created/deadline,
household/actor/captured actor generation/session/turn/idempotency/origin/resource,
actual validated assurance/parameter commitment/policyversion and same-rule
digest/risk. Target only comes from the appropriate closed draft subject field;
no fallback to actor. Enumerate exact closed draft classes rather than getattr
trust. Resource_id stays its original resource, not the target-subject slot.

Kind mapping exhaustively matches PHASE1_ACTION_PROVIDER_ACTIONS:
- memory.* approval-bearing actions => memory;
- identity.enroll and identity.enrollment.cancel => identity_enrollment;
- budget.change => budget;
- provider.review and provider.configure => provider;
- remaining approval-bearing Phase1 names => sensitive_change.
Assert exact set coverage; a new unknown name must fail until explicitly mapped.
Non-proposal preemptive/read-only actions never acquire a synthetic request.

Memory action references approve/edit_approve/reject/expire retain exact
proposal_id_ref/expected_version, memory_link_kind reference, no draftcommitment.
Propose retains nestedproposal_id/version1/intended_stage/full-draft HMAC. Require
nested household/target equals actual signed action scope; it proves intention,
not execution. Other actions have no such links. No new propose/expire provider.
Direct count/sensitivity are recorded only where the exact closed source fact is
demonstrated; otherwise None/unavailable. Do not derive sensitivity from risk.
Storage impact unavailable absent an actual estimate, not a count surrogate.

Underlying memory uses namespacememory/version1, actor=context.actor_subject_id,
target=draft.subject_id, actor generationNone, source resource_type memory and
resource_id=draft.target_memory_id, resource_scopeNone. Requestselfkey is proposal,
not existing-memorytarget. Createdcapturednow/deadlinedraft; all source scope/time
IDs exact. required_assurance/parameter_commitment/origin/policy fieldsNone;
risk/storageunavailable; exact sensitivity public->low, household/personal->moderate,
sensitive->high, restricted->restricted; direct_target_count1. Actioncode
memory.create/replace/delete. No underlying link; full draftcommitment present.
Expired-without-INSERT writes nothing. Retry uses storedcreation not currentclock.

Repository enforces source marker/evidence coherence and matches every retained
immutable scalar it can establish without privatebody. Signed source column
mismatch fails; extra/missing/unknown record kinds or namespace/version fails.
It does not guess fields absent from parent scalar metadata; writer compares
draft-derived facts at actual permitted staging/retry before insertion.
No retrospectively signing a legacy row with today's rules.

## Tests-first implementation and acceptance witnesses

1. Write real stage->SQL assertion RED before adding called hooks: stage through
   real ActionProposalService and LocalMemoryProposalService, then SELECT sealed
   evidence/marker in the same actual UoW. Missing row/marker must be the failure,
   not missing import, fake-signature success or a new return wrapper.
2. Real positive staging for all five kinds via actual provenance/context/draft
   adapters. Inspect/open actual persisted bytes and compare exact captured facts.
   Cover actor!=target, actorless, nullable actionresource, real memorycreate/
   replace/delete and all reference/intended links. No syntheticprovider execution.
3. Commit and rollback witnesses: source/evidence/marker/childauthority/audit remain
   one caller-owned transaction. Failure/cancellation propagates and rolls back,
   no nested UoW/commit. Use actual factory lease; ordinary async wrappers transfer
   primitives only, synchronous memory evidence stays inside its existing callback.
4. Same-idempotency retry retains exact sealed bytes and sourcecreation; changed
   scope/parameters/actor-generation/reference/version/draft fails as today.
   Verify original evidence without today's risk/digest rewrite. Old marker0 row
   plus no evidence keeps existing operation behavior and receives no backfill;
   marker0+evidence, marker1without/bad evidence fail, no downgrade.
5. Full memorydraft HMAC and intended-stage recording agree independently through
   both actualwriters. Same-id different content/reason/deadline/session/subject
   produces different commitment or rejects contradictory scope. Reference has
   exact version. Dedup/read failure itself is later Task5, not claimed here.
6. Poison evidence/marker writes to prove atomicrollback on actual stage, not only
   direct repository insertion. Real expired memoryreturn has no insertedparent/
   evidence; existing child/consent/replacement checks remain intact.
7. Rulecapture witness proves one registry lookup and exact frozen selectedrule,
   with normal configuredassurance and genuine existingchildfloor. Canonical
   policy facts remain exact; display absence cannot conceal mandatory integrity.
8. Test real build_sqlcipher_action_memory_runtime constructs one actual repository
   and real signer from exact keys.action_parameters, supplies same signer to both
   services/repository and shared caller-owned factory. No optionalproductionno-op.
   ExistingfakeUoW unit fixtures may use honest recordingports with mandatory
   constructordependencies; integrationfixtures use real SQL/signatures.
9. Any typecasts/mypy inherited diagnostics are reported, not suppressed. Run no
   unrelated broad suite or concurrently edited fixture imports. Stabilize this
   task's constructor fixtures before running tests that import them.
10. Source preservation: acceptedpure/schema/display hashes unchanged; only owned
    paths change. No cross-thread source edits. No backendread binding yet.

Focused iterations then final gate:
```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_evidence_producers.py tests/unit/actions/test_approval_evidence.py tests/security/test_action_proposal_boundary.py tests/security/test_action_proposal_crypto.py tests/unit/providers/test_proposal_staging.py tests/integration/memory/test_child_memory_proposal_authority.py tests/contract/test_dependency_direction.py -q --tb=short
.venv/bin/pytest tests/integration/actions/test_action_repository.py tests/integration/actions/test_external_execution.py tests/integration/memory/test_sql_memory.py -q --tb=short
```
Ruffcheck/format all exactchangedPythonpaths; strictmypy newproductionmodules and
modifiedproductionmodules, distinguishing genuine newerrors from exact documented
baseline diagnostics. Report full terminalresults, not only successfulcollection.

Report .superpowers/sdd/owner-approval-evidence-producers-task-report.md:
RED/GREEN/exact finalcommands/results/warnings, exactmanifest/9existing-beforehashes where
applicable, preserved accepteddependencies, real callpath witnesses, selfreview,
issues and allterminalhandles. No taskcomplete claim until independentreview/root.
