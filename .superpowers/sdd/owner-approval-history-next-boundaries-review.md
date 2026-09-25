# Next history boundaries — independent design review

**Approved with the precise limits below.** No implementation-blocking contradiction found in the adopted two-stage selection or explicit direct-memory cause. This is design review only, not full verifier/support-association acceptance or authorization to edit the frozen metadata patch.

Read the complete adopted boundary note, corresponding new design section and affected formal plan sections. Named unchanged source checks: local_memory.py:349–409; memory_repository.py:348–381; services/auth/local.py:659–725; async_unit_of_work.py:302–329; unit_of_work.py:65–80. No imports/tests/SQL execution or source changes.

## Same-UoW selection

The existing async UoW enters one actual synchronous UnitOfWork and holds its transaction ownership across run_sync calls; synchronous entry executes BEGIN IMMEDIATE. Thus two scalar stages separated by synchronous pure authentication can remain one transaction/snapshot without private bodies or keys crossing the worker boundary. Original observed_at must stay unchanged, and full verification plus existing post-cleanup current-time fences remain required.

The selected interface is realizable: stage1 exact source/evidence tuples; pure authenticate-before-reference-extraction; primitive household/time/count/UUID vectors; stage2 bounded parameterized batches. Final verification must still revalidate the combined snapshot, not treat the selection tuple as a verified history. Stage1 rejects unsupported/malformed cohorts before support fetch, preventing unsigned payload-directed queries.

Proposal-associated rows UNION exact authenticated IDs UNION reached prepared/claim/source IDs is the necessary distinction from successful-match joins. It retains wrong referenced household/subject/proposal rows for rejection instead of filtering them away. Explicit reached association and missing-versus-conflicting treatment are coherent; arbitrary detached rows remain undetectable as the adopted note honestly states.

The support count includes stage1 envelopes and unique physical support rows, not fetch occurrences. **Implementation requirement:** capacity+1 applies to previously unseen physical rows, not a batch's raw overlapping results. Either exclude already-seen IDs in the bounded query or continue bounded keyset batches while deduplicating; a raw LIMIT(remaining+1) followed by dedup can hide later unseen overflow or reject an otherwise legal overlapping union. This is a concrete implementation constraint of the already-adopted unique-count rule, not a new design option. At capacity, one unseen row must still be detected; repeated same-row hits do not consume capacity. Conflicting data for the same identity fails.

Prepared provider/idempotency metadata additions support actual retained equality checks. Keep admin_session separate from action.session_id; no inferred equality is authorized. Prepared creation may precede request creation. No addition of private display/body columns is needed.

## Direct memory cause and admission

Actual direct decide owns its UoW, runs scalar/body validation and transition inside run_sync, then commits (local_memory.py:349–409). Existing checks require an active nonchild target, reject captured child authority/nonchild-target violations, pending source/version, parameter binding and elevated same-subject auth. The adopted asynchronous consumed-context call can run inside that same owned UoW before the transition; it must not be invoked from the synchronous worker callback or create a nested UoW.

LocalAuthenticationService.require_consumed_context_in_uow:695–725 loads the real grant, checks current subject/recovery authority, requires consumed_at, verifies exact binding and returns the actual stored context. It does not consume again or impose present grant expiry/freshness. Exact reconstructed input/output equality plus all existing memory checks therefore closes field-only synthetic context admission without broadening child/actor authority. No grant-free/fake-action fallback is needed.

Distinct cause direct_memory_decision with null decision_action_id faithfully represents this existing API. Action-backed memory retains its actual action UUID; accepted_action retains original receipt-or-claim association. Neither mere consumption nor an expired source becomes a human decision. Event writing and source transition must be atomic; signing failure/cancellation rolls both back.

**Timing limit:** preserve actual grant_consumed_at separately from transition reviewed_at. Existing direct admission does not require consumption at/after request creation, nor current freshness: memory_repository.py:348–381 compares scope/assurance/parameters without such time rules; local.py's consumed verifier also adds none. Do not import an action-path request<=acceptance equality/order into direct grant consumption. The genuine decision transition must respect the current pending source/deadline; grant<=transition and the authenticated stored grant time are separate facts. Future/rollback-clock handling must fail safely without inventing a new freshness policy.

## Documentation alignment / remaining scope

The newly adopted note/design section is explicit, but older formal-plan excerpts still show the two-cause/nonnullable decision_action_id signature (around210–213) and say mutation admission remains unchanged (around668). These are superseded descriptions, not source blockers; reconcile them in the next exact writer brief so implementation does not accidentally preserve field-only admission or reject the explicit direct cause. This review does not reopen the adopted admission strengthening.

Enrollment generated-result linkage remains pending and is not used to reject these independent boundaries. No proof of wholly detached support, complete legacy history, direct decision event implementation, full selector/verifier, endpoint availability or installed acceptance is claimed. Next source release still needs exact ownership, real-grant positive/negative and atomic rollback/cancellation gates.
