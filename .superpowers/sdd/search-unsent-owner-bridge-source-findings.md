# Owned ordinary route removal: current source findings

2026-09-23. Source-only independent review by `/root/unsent_owner_bridge_design`,
with root readback of the named handoff/bridge/native paths. This is preparation,
not an adopted full integration design or test release. Full Phase 1 scope stays
open. The separate read-only budget-proof prerequisite is released independently.

## Concrete defects beyond the dangling status index

1. `_clean`'s early route-close catch stores an error but leaves `drained=True`.
   Its later resource-scope loop can enter another route cleanup after a failed
   original. The owned repair must set `drained=False` on early failure; a retained
   unresolved original can never be bypassed by the second close site.
2. `finish` clears cleanup/lease/producer ownership even when `_prepare_finish`
   returns false because it has a retained original. `_prepare_finish` sets the
   one-shot `finish_attempted` flag before its pending check. New lifecycle pending
   checks must precede both actions, preserving exact cleanup and original on
   unresolved recovery. Do not treat false readiness as permission to erase owner.
3. Existing `status._bind` retains the original only after successful entry. The
   lifecycle must note the exact original before its entry await, then bind its
   actual transaction ID after entry; aliases cannot replace it.
4. Native `transaction_outcome=None` can mean pre-allocation entry failure. Even
   after `aclose` returns, None itself does not expose affirmative full-exit proof.
   Need a concrete never-entered observation contract or honest unresolved state;
   do not invent a rollback or transaction identity. A source-only native-contract
   review is investigating this separately before final design adoption.

## Recommended retained state shape

Use a separate zero/one-current `_RouteRemovalAttempt` beside `slot.attempt`, with
mutual exclusion at all ordinary and lifecycle issuance/claim/pending/finish gates.
It holds an opaque preparation token; exact actual cleanup-task identity; captured
acknowledged cursor/admission tuple; settlement future; exact original; real tx ID;
sealed immutable lifecycle mutation permit; primitive capture; explicit empty,
unsent or preserved disposition; and a retained candidate. No arbitrary batch or
historical authority is manufactured. Preparation and sealed permits are distinct;
never mutate frozen permit fields after issuance.

Owner sequence: prepare → note-original → actual entry → bind → read capture →
seal → first write claim and exact revalidation → real mutations/outbox → retain
candidate → commit → full original exit/recovery → exact owner acknowledgement.
Capture returns native-safe built-in primitives, never ORM rows/contracts/fences.
Worker identity is the actual bound transaction ID; exact permit/fence identity
and source bytes stay retained privately. No candidate is sourced from SQL's newer
revision, and result delivery is not proof of commit or exit.

The two real close sites must thread actual `(handoff, record, cleanup)` to a
mandatory owned route method. Citation cleanup remains turn/reason based. Direct
historical turn-ID cleanup does not thereby gain live-slot ownership.

## Acknowledgement and classifications

- Unsent: atomic finance/marker/canonical source/index removal and one surviving
  current CAS r→r+1, phase closing, route NULL. Preserve reservation, validation,
  admission, household pointer and pending cleanup. Reopen strict proof after
  consistency and record `_Candidate(effect='cursor')` before callback return.
- Candidate accounting IDs must come from the genuine reopened proof. In the
  consumed case the acknowledged cursor can predate consume and thus have no
  provider-call ID. Do not incorrectly require the new candidate to equal old
  sources with only route removed: legitimate retained call evidence may be added.
- Preserved sent/settled: verify full source/accounting/receipt chain, keep all
  status/source/finance rows, retain a distinct no-status-effect candidate and the
  genuine reconciliation outbox with empty revoked IDs in the same original.
- Checked empty: exhaustive canonical and index turn scans; retained current must
  expect no route/receipt. A rolled-back start has no acknowledged cursor and must
  prove absence for its exact operation/turn, not borrow another row's cursor.
  A preceding unrelated completed current is not a newly admitted operation.
- Missing expected source, ambiguous extra/historical target, source/finance
  corruption, incomplete coverage or stale revision reject. Never call these empty.

Removal acknowledgement never advances cleanup cause generation or resource
scopes, never retires the slot and never supplies Gate B. Known committed/full-exit
candidate can install even after lost result/cancellation. Unknown/incomplete or
committed-without-required-candidate remains retained and fences new writes.
Primary exception identity survives secondary exit/ack failures. Later causes
close issuance immediately but cannot revoke already claimed writes.

## Remaining integration proof obligations

Mandatory owned capture/writer; exact source/index/current predicates and whole-set
preflight guarding old bulk-helper bypasses; genuine cleanup-owner positive and
sent/empty fixtures; actual cancellation/partial-entry/lost-result/unknown/SQL-exit/
facade-release/ack-mismatch/rowcount rollback tests. Any recovery runs on the same
cleanup task, never fixture teardown or a borrowed owner. Legacy, consent, profile,
restart, Gate B and full Phase 1 completion remain independently required.
