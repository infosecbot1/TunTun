# Owner approval memory-event writer: current delta and next boundary

Status: read-only source map. This note reuses
`owner-approval-memory-event-hooks-preflight.md` and its root note; it does not
repeat their broader closure inventory. Current source supersedes the historical
open design question for direct decisions: `owner-approval-history-next-boundaries.md:95-130`
adopts `direct_memory_decision`. No source, test, import, SQL, or live-system action
was performed.

## Current-state delta

- The signed model is no longer the preflight's two-cause prototype.
  `services/actions/approval_evidence.py:248-305` now has exact causes
  `accepted_action`, `memory_decision`, and `direct_memory_decision`, and carries
  both `reviewed_at` and mandatory `grant_consumed_at`. `memory_decision` requires
  a non-null action ID distinct from the underlying request ID;
  `direct_memory_decision` requires a null action ID. Claim, receipt, and
  enrollment IDs remain null for both memory causes.
- The generic frozen port already provides authenticated-request reads and raw
  decision/closure insertion (`services/actions/approval_evidence_port.py:17-58`).
  It does **not** provide a mutation-owner-safe semantic operation which loads the
  original memory request, derives its commitment, fixes the cause-specific null
  fields, and writes/replays the event. Mutation owners must not construct a
  commitment or raw evidence from mutable source columns.
- No current memory mutation calls `put_decision_in_tx` or `put_closure_in_tx`.
  Existing `LocalMemoryProposalService` dependencies at
  `adapters/sqlcipher/local_memory.py:102-124` are request-staging dependencies;
  they do not make either decision path an event writer.
- There is no memory-proposal "withdraw" mutation in current production source.
  The mapped terminal writers are human approve/edit-approve/reject, elapsed
  expiry, subject revocation, child-consent revocation, and profile deletion.
  Expiry remains a no-human-decision transition; no invented withdrawal event is
  required.

## Requirement to actual mutation boundary

| Required history fact | Actual call site and available authentic inputs | Missing hook / transaction owner |
|---|---|---|
| Action-backed child approve, edit-approve, or reject | `adapters/sqlcipher/child_memory_decisions.py:130-220` verifies exact command/action binding, a distinct `action.draft.proposal_id`, real stored consumed context (`193-197`), pending source, current guardian and consent. The actual transition time is `now` from line 184; the original grant ID/time and actor come from the exact returned `AuthContext`. | Add a mandatory child-memory history dependency. In the existing `persist` callback (`310-418`), record after the successful source/result mutation and before each return: reject at `328-330`, approve/edit-approve after `416-417`. The enclosing caller-owned UoW at line 420 owns both source and event; a writer failure must roll both back. Cause is fixed `memory_decision`; key is the underlying proposal ID/version; `decision_action_id` is the distinct validated action proposal ID, never the underlying ID; `grant_consumed_at=exact_auth.consumed_at`; `reviewed_at=now`. |
| Direct non-child approve, edit-approve, or reject | `adapters/sqlcipher/local_memory.py:349-409` owns one UoW and currently performs field/source checks and transition inside one sync callback. The adopted boundary requires the real `LocalAuthenticationService.require_consumed_context_in_uow` before transition, inside this same UoW, exact returned-context equality, and no nested UoW or new freshness rule. | Still unimplemented. Restructure so exact source/binding validation needed to identify the decision is performed without mutation, await the real consumed-context check in the same UoW, then perform source transition plus semantic event insertion in one `run_sync`. Cause is fixed `direct_memory_decision`, `decision_action_id=None`, with the real returned grant/time and actual transition time. At/after deadline, keep the existing expired transition and write no decision. This is a later writer slice; the underlying request ID must not be relabelled as an action ID or omitted from history. |
| Subject revocation closure | `services/identity/subject_revocation.py:434-461`; existing callback owns pending household/subject expiry and has no initiating actor. | As mapped in the preflight: select the exact pending keys before update and preserve first `subject_revoked` closure in the same callback, actor null. |
| Child-consent revocation closure | `services/identity/revocation_handlers.py:21-124`; existing callback has the real revoked receipt, an independently scoped memory UPDATE and guarded action UPDATEs. | Capture pending memory keys using the memory UPDATE's exact household/child/captured-receipt/guardian predicate, even when no deciding action exists. Separately capture only action keys whose actual UPDATE satisfies all claim/receipt exclusions. Preserve first `consent_revoked` closure for each reached source in the same callback, actor `receipt.actor_id`. Do not create a second decision or restrict memory selection to guarded action rows. |
| Profile-deletion closure | `_close_profile_deletion_inventories` in `adapters/sqlcipher/data_lifecycle.py:1894-2016`, called at `2817`, `2857`, `2929`, and `2948`, receives exact household/profile/actor/time in the destroyer's owned transaction. | Capture both exact pending memory keys and pending household/profile action keys excluding the deciding deletion proposal, before their respective UPDATEs. Preserve first `profile_deleted` closure in that same transaction. All four helper calls need the mandatory dependency. An earlier cascade `subject_revoked` closure remains first. |

The closure mappings above are unchanged from the accepted preflight. An earlier
signed decision remains immutable when later lifecycle work runs; closure writers
only describe the genuinely reached pending request set and must not synthesize a
replacement decision.

Root correction2026-09-22 (actual fullsource3b502b, original preflight16–18):
the earlier version of this note incorrectly described memory consent closure as
limited to rows reached by guarded action updates and omitted supporting action
closures from the profile row. The actual memory UPDATE is independent; the
original preflight already required both namespaces for consent/profile owners.
The table now matches those actual predicates. This is source-grounded planning,
not a production mutation or a new authority.

## Exact semantic interface needed

The stale preflight prototype omitted `grant_consumed_at`. The current child
writer needs a service-owned, synchronous same-transaction operation equivalent
to:

```python
def record_action_backed_memory_decision_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    key: ApprovalRequestKey,
    household_id: UUID,
    decision: Literal["approved", "rejected"],
    actor_subject_id: UUID,
    reviewed_at: datetime,
    grant_consumed_at: datetime,
    grant_id: UUID,
    decision_action_id: UUID,
) -> None: ...
```

Its concrete service authenticates the existing request through the frozen
evidence port, derives the exact request commitment, fixes cause to
`memory_decision` and claim/receipt/enrollment to null, then delegates exact replay
handling to the existing repository. The producer supplies only facts it already
proved. A companion direct method can later fix cause to
`direct_memory_decision` and action ID to null; closures need the already-mapped
`preserve_first_closure_in_tx` semantic operation. These are internal service
boundaries, not new public authority or policy.

## Next exact bounded implementation boundary

Implement **only the action-backed child decision writer first**. It is complete
without the later closure set and avoids the live Task4 shared files.

1. Add the small service-owned semantic memory-decision writer and pure unit
   tests for exact request authentication, commitment derivation, all frozen
   fields, replay, and writer failure.
2. Add the mandatory dependency to `SqlChildMemoryDecisionService` and the two
   same-callback insertion points in `child_memory_decisions.py`.
3. Wire the concrete service in `bootstrap/action_memory.py` from the existing
   same-key `approval_evidence` and `approval_commitments` already constructed at
   `action_memory.py:665-697`.
4. Extend `tests/integration/memory/test_child_memory_decisions.py` using its real
   `child_runtime`: approve, edit-approve, reject, distinct underlying/action IDs,
   exact actor/grant/grant-consumed/review times, replay, and injected event-write
   failure/cancellation proving source, result, authority, and event rollback.

Constructor fallout is narrow: current source has only the production
`SqlChildMemoryDecisionService(...)` construction at
`bootstrap/action_memory.py:686-696`; the integration suite reaches it through
the real bootstrap fixture. The `LocalMemoryProposalService` helper at
`tests/integration/memory/test_sql_memory.py:101-112` does not construct the child
service and need not change for this first slice. Any assembly test that asserts
the collaborator graph should assert the new real mandatory writer rather than a
nullable/no-op substitute.

After that slice freezes, the direct writer is a separate bounded change requiring
mandatory real `LocalAuthenticationService` injection into
`LocalMemoryProposalService`, its real-grant fixtures, and the adopted no-action-ID
event. The closure slice must wait for a shared-file handshake: the active Task4
owns `bootstrap/container.py` (and its current identity-handler construction), as
well as `services/auth/local.py`, the new action-closure adapter, and three tests.
Memory closure work does not need Task4's action adapter or auth source, but it
unavoidably needs `container.py`; profile deletion also needs the four destroyer
helper call sites and their fixture constructors identified in the preflight.

## Remaining decision status

No unresolved product decision was found. Direct non-child provenance is adopted:
real consumed context, `direct_memory_decision`, and no fabricated action ID. What
remains is implementation and real-SQL proof. The only sequencing issue is the
`container.py` ownership overlap with live Task4; the child decision slice above
has no such overlap.
