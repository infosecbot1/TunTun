# Ordinary unsent removal — next source preparation

2026-09-23. Source-only findings returned by `/root/unsent_source_removal_design`.
No implementation, test execution or design adoption follows from this document.
Root must inspect the named source/contracts and settle concrete proof/primitive
formats before an implementation release. This preserves the whole Phase1 scope.

## Revalidated defect and exact ownership

The existing `_OperationHandoff._request` closes the exact status slot, and
`_clean` drains the original previous attempt and owns `_Cleanup`. Both early
route close and later `_direct` discard that authority, passing only turn/reason.
`SearchRouteTurnLifecycle.close_turn` opens its own UoW and commits genuine
budget/consume/source deletion without index/current mutation, status candidate
or ack. The two known genuine consumed/unconsumed persistence cases consequently
leave index1 where0 is required. Existing strict repository proofs must stay strict.

Observed source identities (prefixes; not a future freeze): handoff898fb2915307,
status_writes505ab5927f98, route_authorization5433ab318e4c,
search_status_repositoryf634038efbb1, containerbbbe9622684f,
persistence tests99c7d8a16539. Same HEADf779ee813929fdcf142d4adc681d2704c83f3a09.

## Candidate coherent independent unit

Complete ordinary unsent removal under the existing genuine live cleanup owner,
including original entry/exit/recovery and same-slot acknowledgement. Use a
zero/one-current-target specialization of the retained lifecycle-original attempt
in the existing owner-refinement report, not optional direct authority or a fake
historical owner. Split route/citation protocols so real route ownership is mandatory.

Proposed private entry `SearchRouteTurnLifecycle.close_owned_turn` receives actual
handoff, record, cleanup and reason. Same handoff/bridge provides lifecycle attempt
prepare, note-original-before-entry, bind-after-entry, source seal and ack operations.
Repository provides capture_route_removal_in_uow and remove_route_source_in_uow.
Names/signatures are suggestions, not an already accepted protocol.

Required sequence:

1. Exact `_cleanup_owner(record, cleanup)` and closed live slot; capture acknowledged
   cursor only after prior attempt full exit/ack. Both close sites thread that owner.
2. Retain the actual original before entry await; bind the real transaction ID after
   successful entry. Current `_bind` alone cannot observe a partial entry.
3. In that original, prove source/current/index/accounting and return only native-safe
   primitive descriptors. Seal canonical source bytes and exact equal source/current/
   index revision under captured slot key. Observed newer revision cannot refresh owner.
4. First writing callback claims the retained attempt and revalidates full target
   classification/source bytes/fence before release or outbox. Unexpected historical
   or multiple targets reject without partial writes.
5. Atomically reuse genuine budget release; close an exact begun consumed call;
   delete exact consume marker, canonical route and index; one current CASr→r+1
   to closing with routeNULL, preserving reservation, validation, admission and
   pending-cleanup data. Check exact row counts. Reopen proofs after consistency.
6. Retain surviving-current cursor candidate before callback return. Same task
   commits and fully exits/recovers with aclose, then acks exact original/slot.
   Preserve primary exceptions. Known committed cancellation can install candidate
   after exit; unknown never licenses replay.
7. Removal ack must not advance acknowledged_cause_generation, apply cleanup scopes,
   retire or declare terminal completion. Existing generic cleanup `_ack` does
   advance that generation, so distinct lifecycle handling is required.
8. Seal checked empty/sent outcomes too. Genuine no-target may rollback read-only;
   sent state preserves source/index/finance and real reconciliation outbox. Missing
   expected source is corruption. Missing required candidate remains unresolved.

Two bypasses require attention in the same change: subject-purpose invalidation in
route_authorization.py and PrivacyRouteReceiptRepository.revoke_turn call the old
destructive helper unprepared. Unprepared indexed-source deletion must reject
before financial/source writes; the original transaction rolls back earlier
associated writes. No optional uninstrumented deletion fallback.

## Verification and remaining distinctions

Migrate the two persistence cases through a genuine cleanup owner, retaining all
existing finance/source/marker/outbox assertions and checking exactr+1, unchanged
watermark/validation and strict proof. Additional needed cases: rollback between
destructive stages; queued/claimed close ordering; wrong owner/token/original,
stale current/index/source and copied/replacement fence; partial entry, lost result,
commit cancellation, incomplete exit, unknown, ack failure; sent/checked-empty
behavior; atomic rejection of unprepared shared-helper callers.

Implementation source scope likely includes handoff, status_writes, route_authorization,
search_status_repository, workflow route protocol, container dependency injection,
and guarding the privacy caller; actual plan must enumerate exact files and tests.

Legacy/historical removal still lacks authentic outer ownership and removed-candidate
acknowledgement. Do not reconstruct it from old route IDs. Consent authority timing
and identified-selection policy remain separate pending major decisions. Even correct
ordinary removal leaves `_clean` pending at unresolved GateB terminal/completion;
tests must expose that honestly instead of pretending full cleanup succeeds.
