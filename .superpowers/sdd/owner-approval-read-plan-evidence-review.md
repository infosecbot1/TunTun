# Approval plan — evidence/storage/history review

2026-09-21. Planning review only, limited to Tasks 2/3/5 and their fixed evidence contracts. Adopted display semantics are not reopened. No tests, schema/source edits, Git or live operations.

## Verdict

**Revise before implementation authorization.** The transactional producer → signed scalar evidence → body-free historical verification design is viable, but the plan has concrete callsite/ownership and proof-interface gaps. None requires major product approval; resolve them as technical plan corrections.

## I1 — actual execution and construction owners differ from the plan

Plan `:248` names `ActionExecutor.execute_in_uow`; that method is on **ActionMutationCoordinator**, `services/actions/executor.py:553,804–943`. `ActionExecutor` is the delegated preparation/execution engine, not the original-grant/receipt replay owner. Attach the first-decision write in the coordinator's actual new claim/local receipt branches, preserving replay branches `:816–890`; do not add another similarly named method or write on a retry grant.

Tasks 2/3 name `bootstrap/container.py` for dependency construction but omit **bootstrap/action_memory.py**, which actually constructs `ActionMutationCoordinator` (`:656`), `LocalMemoryProposalService` (`:666`) and `MemoryLocalActionProvider` (`:686`). Add that construction owner and affected exact factories/protocol signatures to the task manifest. Container wiring alone cannot satisfy mandatory injected evidence dependencies without changing the real constructor callsites.

## I2 — invalidation writers omitted from owned source and evidence hooks

Task 3 owns subject_revocation.py but not two existing writers that change the same logical request lifecycle:

- `services/identity/revocation_handlers.py:103–120` expires pending child memory requests when their captured consent is replaced/revoked, clearing the decision grant. It also invalidates supporting memory decision actions at `:85–101`.
- `adapters/sqlcipher/data_lifecycle.py:1971–2003` expires pending action requests and memory requests during profile deletion, with no human decision grant.

For newly marked format-1 requests, these writers would change live source state without the planned signed invalidation evidence. The reader must then either fail legitimate new history or infer closure/cause from an unsigned update, contradicting the producer contract. Add both actual transaction hooks and ownership, plus rollback/first-decision-preservation tests. Define source-terminal + already-accepted evidence explicitly: subsequent closure must not overwrite approved/rejected decision evidence. Scope the evidence key so a memory approval action and its underlying request do not acquire duplicate decision rows.

## I3 — grant binding MAC is not a MAC over historical grant facts

Task 3 `:257–269` needs an exact proof interface, not just an adapter around `_load_grant`. In `services/auth/local.py:1497–1539`, ordinary grants authenticate **canonical ActionBinding only**. The selected grant ID, assurance, issued/expires/consumed timestamps are not inputs to that binding MAC. `_consume_current_grant`/`consume_in_uow` store consumed time separately (`:659–693`), and retries/revocation remain distinct causes. Consequently a returned immutable historical object must not label all selected fields as cryptographically verified simply because `_load_grant` succeeded.

Specify separately (a) authenticated binding facts, (b) row metadata requiring exact committed-transition corroboration, and (c) the evidence that authenticates original review time. New signed decision evidence can bind all of these in the real transaction. For legacy external claims, `services/actions/claim_audit.py:245–280` shows a commitment payload including original grant ID and auth_consumed_at, but the plan must name how it selects/verifies that exact retained audit commitment and reconstructs every required primitive without the full draft. Prepared/enrollment scalar links alone are not signatures over consumed_at. Unsupported timestamps remain null only after independently proved decisions; unsupported mandatory identity/terminal integrity remains whole-page unavailable. Add a test that tampers consumed_at while leaving the binding MAC valid.

Positive narrow finding: child record authority has a genuine body-free verifier, `services/memory/child_authority.py:143–165` (`require_record` authenticates the signed primitive authority). Do not unnecessarily reject that cohort merely because proposal/final-claim verification separately needs content. Specify exactly which request/version/decision facts this signed authority establishes and which still require other evidence.

## I4 — action source-version FK is not yet a realizable fixed contract

Fixed contract 4 promises an exact source-row/**version** FK. Memory already has the necessary unique `(proposal_id, proposal_version)` index from `0019_child_memory_proposal_auth.py:17–22`, and current `0005_memory.py:134` constrains proposal_version=1. Action proposals instead have an `id` PK and textual schema_version, not an integer request-version parent column (`0004_authentication.py:159–190`). The plan correctly forbids parsing schema_version as the request version, but never chooses the DDL that makes its promised action FK valid.

Resolve explicitly: either add a checked immutable source request_version=1 plus a parent unique `(id, request_version)` index, or specify action evidence FK→id plus evidence CHECK(version=1) under the one-immutable-ID contract (and stop calling it a composite source-version FK). Preserve migration upgrade/downgrade and existing triggers/indexes. Keep grant/claim/receipt support identifiers from accidentally becoming retention-extending restrictive foreign keys; only the request ownership chain should determine evidence lifetime. Cascade tests must use real parent deletion, not deletion of evidence alone.

## I5 — successful memory.propose dedup link has no named called interface

Task 2 `:197–200` asks the memory stage writer to capture an underlying link “via the actual writer result,” but its real signature is `LocalMemoryProposalService.stage_in_uow(uow, draft: MemoryProposalDraft, context: ProposalContext)` (`local_memory.py:139–145`). Neither argument carries an initiating action-proposal ID. The current `MemoryLocalActionProvider` supports only approve/edit_approve/reject (`services/actions/providers/memory.py:24–65`), not memory.propose. Registry membership is not proof of a called staging provider.

Name the actual caller/link carrier before promising this dedup witness. If no existing memory.propose execution path exists, do not invent successful action→memory linkage or add a new provider as incidental read work. Stage underlying memory requests through their actual writer, capture exact links for the decision actions that do carry proposal_id_ref/expected_version, and make any unsupported mandatory action→memory relation an explicit fail-closed cohort. If an existing caller supplies that initiating identity elsewhere, identify its exact signature/transaction in the plan. A later link must be independently authenticated rather than mutating immutable staged request evidence without a defined update contract.

## Additional technical boundaries

`ActionValidator.validate` does fetch the actual rule once (`validator.py:34–79`); the proposed new validated-facts return can preserve that decision point. `ActionProposalService.stage_in_uow` has a real same-UoW new-insert branch and an earlier idempotent-return branch (`proposals.py:311–365`), supporting the proposed write/no-retrospective-backfill split. Local memory inserts inside `stage_in_tx` and returns expired without insertion for already elapsed drafts (`local_memory.py:206–275`); evidence must follow actual insertion, not every returned MemoryProposal.

`PrivateCommitmentService` exists at `services/identity/runtime.py:137–145` and accepts Task1IdentityKeyMaterial, exposing commit_private only. The new wrapper must define canonical request/decision bytes and constant-time comparison itself, with exact material/key identity; do not assume an existing require_request API. The plan acknowledges unknown-key failure and body-free legacy limitations correctly.

Task 5 currently names a synchronous primitive selector and says historical verification runs outside the worker, but gives no exact verifier call/result contract. Resolve whether Task 3 verification is pure on a bounded captured primitive graph or an async same-UoW adapter that loads retained grants/audit evidence; it must not open another UoW or perform synchronous SQL on the event loop. Define the frozen verified result consumed by projection, keeping unverifiable raw source distinct from verified evidence. This is an interface completion, not a new architecture requirement.

Some guessed source paths were absent and resolved to actual modules via narrow filename/symbol searches. No source inventory was repeated. Physical purge behavior was not established by the inspected retention planner alone; the plan should name the actual purge/delete caller in its migration gate before claiming tested retention compatibility. Root should resolve the five concrete findings and verifier boundary above, then promote the bounded plan; no blanket display-policy approval blocker remains.
