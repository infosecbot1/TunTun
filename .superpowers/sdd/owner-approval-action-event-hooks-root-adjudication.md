# Task3 action-event hooks — root technical adjudication

Root fully read preflight5ecb14 but does NOT adopt its external-finalizer-only
decision timing or its proposed new actor threshold upper cap. Source evidence:
executor.py execute_in_uow804–940/finalize994–1063 (b1a53e), actual
api/mutations.py438–515 commit boundary and design103–143 (9d8e03), plus actual
auth/local._authority_generation (ca2b05). This note controls future writer brief.

1. Accepted action decision_action_id is proposal.proposal_id, the actual deciding
   action. Memory decision events instead retain their actual deciding action ID.
2. Local path: after actual receipt validation/storage and mark_executed, before
   existing audit/return, write approved/accepted_action with original exact auth
   grant and auth.consumed_at, claim_id=None, receipt_id=exact receipt. Same UoW
   rolls back all effects on failure. Receipt outcome is not human rejection.
3. External path: actual execute_in_uow creates/verifies a pending execution claim
   after grant consumption/current-proposal admission and before prepared commit.
   Write approved/accepted_action in THAT same transaction, after exact newly
   created pending claim validation and before returning PreparedExternalExecution.
   Bind original auth grant/time, claim_id=claim.claim_id, receipt_id=None.
   The actual API then commits grant+claim+prepared external_pending; only afterward
   complete_post_commit sends/recovers/finalizes external execution. A failed or
   ambiguous later workflow must therefore preserve the original approved request.
   Finalizer-only signing would incorrectly leave such committed approvals pending
   or expired and violates the adopted product model; it is not accepted guidance.
4. Existing pending/sent/ambiguous external replay must require the original
   verified decision for format1, not wait for success or mint a new decision.
   Existing result/claim conflict and current authority behavior remains intact.
   External finalization/recovery/succeeded replay verifies the immutable original
   decision and linkage; it does not replace its grant/time or fill receipt_id
   later. Present mutable claim/receipt support may bind later fulfillment while
   the signed original event's receipt remains None. Local replay likewise
   verifies its original event before consuming any permitted retry grant.
5. Thus record/require semantic port receipt_id must permit None for initial
   external accepted claim. No always-success/default port, nested transaction or
   grant reload choosing a later arbitrary timestamp. Format0 legacy remains
   ordinary mutation behavior without retroactive signatures;1 missing/bad fails.
6. Actor revocation is one existing run_sync callback containing current local
   authority revocation + signed matching pending-request closures. Preserve first
   closure/earlier decision and source status. through_generation uses existing
   exact int>=1 semantics, not a newly invented2**53-1 upper bound; SQLite/source
   boundaries remain their own existing contracts. No initiating actor is supplied,
   so closure actor stays None. Request generation remains original captured one.

Required positive counterexample to finalizer-only implementation: actual
external grant+claim commit with no receipt already has verified approved event;
later ambiguous/cancelled/failed operation and actor closure do not erase it.
Rollback of the initial preparation leaves no claim/decision/consumed grant.
An issued-only or revocation-consumed grant with no accepted transaction creates
no approved event. Existing memory decision/expiry and other Task3 obligations
are unchanged. These are internal source binding corrections, not new authority.
