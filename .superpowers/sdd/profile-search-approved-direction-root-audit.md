# Profile-search deletion: approved direction and ROOT source audit

2026-09-24. SOURCE ONLY. No production/test edits or runtime execution.
Newest user "approved" answers the previously presented profile-search question.
This records the decision and implementation constraints, not acceptance of the
old prose proposal as an executable plan.

## Adopted direction

Search work must be bound to a verified profile before it can produce profile-owned
search state. Profile deletion may quiesce only that target's work before removing
its data. Uncertain drain/commit/cleanup leaves the target fenced and deletion
pending; it does not produce a success receipt. Unrelated profiles are preserved.

No household-wide pause, terminal audit source, consent-revocation redesign,
owner application boundary, real device/network/installation operation, or Git
write follows from this approval. Small implementation choices within the adopted
direction do not require another user approval.

## Corroborated current-source facts

Read-only outputs e499dc/67a4ef covered the complete original cleanup proposal.
Fresh source reads 9096f7/642f7c/f2eb7b/2d6906/c0808e/b51498/260c6f show:

1. SessionAdmission (services/sessions/manager.py:30) has household, turn and
   context-session identifiers, but no profile binding. The active-context lease
   protects session lifetime, not profile authorization.
2. ControlledSearchWorkflow.decide (services/search/workflow.py:936) calls
   handoff.begin, persists starting, and persists deciding BEFORE _decide calls
   the authority provider (1236). Adding subject metadata only when the route is
   written does not cover pre-route state.
3. The actual production authority provider is
   bootstrap/container.py:_ProductionSearchTurnAuthorityProvider (2101).
   It uses identity.require_current_for_turn under the active context lease,
   verifies IdentityDecision status/expiry, resolves the persona, and re-reads
   active subject household/class/generation in SQL. ProviderTurnContext itself
   carries messages and hashes, not an identity authority.
4. The provider currently uses subject_id=None for guest/nonverified identity.
   A new persisted binding must distinguish an intentionally guest operation
   from legacy/unresolved linkage. A missing subject field cannot mean both.
   Do not re-identify an admitted guest or rebind an existing operation to a later
   speaker. Exact route and later reasoner bindings must agree with admission.
5. SqlSearchStatusRepository.start_in_uow (360) inserts the current projection
   and advances the household watermark atomically. Current persisted columns
   lack both subject linkage and a process epoch. Its private start permit is
   already process-bound; persisting a caller-supplied UUID is not equivalent.
6. _OperationHandoff.begin (502) synchronously resolves actual admission and
   creates one privacy lease/status slot. A second bridge or reconstructed
   record would not own the original producer.
7. _SearchStatusBridge._close (1567) irreversibly records a close cause; _pending
   (1619) sees a normal attempt only after original-UoW binding. A profile
   quiesce implementation must also cover entry-in-progress before that binding.
   It must not label a throwing synchronous issuer a reversible pause.
8. Handoff.failed (603) converts cancellation/error into ordinary cleanup.
   Profile quiesce must specify how that callback yields to the profile removal
   owner without minting cancel/error terminal provenance, issuing another
   mutation, self-joining, or dropping the original transaction/producer handle.
9. ProfileDeletionService.delete_or_resume (223) creates/resumes an open job,
   then clears session identity before calling the destroyer. The approved
   quiesce must occur before this clearing, and any uncertain outcome must leave
   the job open with the target still fenced.
10. The real external action path already consumes/revalidates the grant and
    accepted proposal, validates policy, and commits the sent claim before
    LifecycleExternalActionProvider.execute invokes deletion
    (services/actions/executor.py:690-834;
    services/data_lifecycle/export.py:1230-1293).
    Preserve this accepted precommitted dispatch contract. Do not move grant
    consumption to a new transaction or call a copied AuthContext/durable open
    deletion row proof that an arbitrary new caller is authorized.
11. SqlProfileDeletionJobRepository.begin_or_resume (data_lifecycle.py:3103)
    structurally validates command/auth, then writes an idempotency row. It does
    not authenticate an independent producer. If the new owner needs an opaque
    action capability, its issuance must be wired to the actual accepted caller,
    not inferred from this row.
12. The destroyer finalizes provider accounting, removes profile search sources,
    then applies the generic cascade. The cascade repeats ordinary search
    cleanup and requires globally complete coverage. This is the verified
    connected deletion failure, not a fixture failure.
13. Existing profile cleanup completeness checks only the canonical route graph
    (route_authorization.py:1371). It does not prove current/index/binding absence.
    The final post-delete check and backup-reconciliation replay must be extended
    together with the destructive transaction.
14. CoreProcessLease (bootstrap/lifecycle.py:34) provides the lifetime-held
    exclusive process fence. A different UUID alone does not prove the previous
    producer has stopped. Restart deletion must consume actual held process
    authority and exact persisted linkage, never just absence of a live slot.
15. Production creates the status bridge/repository before the lifecycle provider,
    but composes the actual ControlledSearchWorkflow later. The solution must
    wire one shared lifecycle authority across those phases and fail closed for
    an installed graph with missing ownership; no optional silent fallback.

## Implementation constraints to carry into the concrete design

- Capture identity before any profile-linked durable status is created, and
  retain one immutable operation binding through route/reasoner publication.
  Revalidate the actual subject generation and pending-deletion fence in the
  authoritative start transaction to cover preparation/admission races.
- Bind profile fencing and new admission on the same real issuer; do not wait
  for a producer while holding the deletion writer transaction.
- Retain every original claimed or entry-in-progress mutation through terminal
  transaction outcome and native exit. Cancelled waiters do not transfer ownership
  or prove rollback. An unclaimed revoked callback cannot later claim.
- Once the target is drained, capture exact current/index/source keys and
  revisions in the deletion UoW. Remove the full target graph atomically, preserve
  unrelated rows and last_sequence, and never recreate or promote an operation.
- Issue a private one-shot same-UoW completion only after exact post-state proof.
  Bind issuer identity, nonce, profile, active transaction and deleted route IDs.
  The specialized cascade path omits only duplicate web-search invalidation;
  all cloud purposes, other families and outbox/signals remain unchanged.
- Do not loosen ordinary complete-coverage preflight. Incomplete legacy coverage
  must stay honestly incomplete. Unknown legacy pre-route ownership cannot be
  guessed or assigned to the deleting profile.
- A rollback or unresolved commit leaves the same target fenced and job pending.
  A known commit may retire the slot only after the original native exit and
  exact durable post-state verification. A delayed producer cannot resurrect it.
- A new migration must not collide with the independent owner-lockout0025 draft.
  Resolve sequencing once exact durable linkage is selected; neither draft is
  implemented and package/head assertions must move with the selected graph.

## Current evidence and next bounded work

Connected acceptance remains seven passed/one failed, as recorded in
continuity-connected-acceptance-root-diagnostic.md. Startup81 remains accepted.
No tests were re-run to manufacture activity during this source/design checkpoint.

Next source-only work is the exact authenticated admission and persisted binding
design, then the quiesce/removal/cascade interfaces and complete RED tests. The
existing 675-line proposal remains a coverage checklist, not dispatch-ready code.
Independent review and ROOT's source/fixture audit precede runtime transfer.

ROOT owns all runtime, no live handles. Full Phase 1 remains active and unfinished;
no delivery or home-playtest time estimate is supported by this checkpoint.
