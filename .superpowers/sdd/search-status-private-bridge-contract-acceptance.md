# Search Status private bridge — executable contract acceptance

2026-09-23. SOURCE-CONTRACT ACCEPTANCE ONLY. No private bridge implementation,
runtime correctness, producer integration, production readiness or Task 3
completion is claimed. Full Phase 1 remains active.

Root accepts corrected execution contract SHA256
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f.
Independent same-reviewer rereview SHA256
2e98c8a0fac48e5da12c175b12f6822878df038f9f05397848ebe809508a11d0
is C0/I0/M0, source/spec aligned and bounded executable contract approved.
Root read it in full at1695f8; final hashes independently matched atdb2795.

Root fully read original527-line contract42122855 and original independent
review203202b9. Root adjudicationc6deab2e adopted both Important and the Minor
correction under delegated internal design authority. All corrected permit,
claim, cause, finish, lifecycle and TDD ranges were read at a4e1f2/8b4f38/
a949f4/588c9a. Root's only final text edit was the factual paragraph saying the
separate repository read foundation is now in progress; mutation API is absent.
This changes author68894215 to reviewed ae4caf2b, with no interface change.

## Accepted corrections

- Actual authorized outer lifecycle owner fences and drains bound/claimed work
  before entering its mutation UoW. No worker/entered helper waits on another
  original transaction or obtains cancellation authority from target IDs.
  Actual source and authority are revalidated in the mutation transaction.
  Current already-entered consent coordinator requires explicit outer-owner
  refactoring; this contract does not fabricate a pre-entry authorization.
- Actual bounded cause generation/event is validated atomically at worker claim.
  A pre-claim new cause invalidates the unclaimed finalization; post-claim known
  committed terminal result is preserved, then new causes/scopes are handled
  through the accepted close_requested preservation edge before real finish.
  No failed-to-interrupted rewrite or new Gate B source is authorized.
- Active body-task authority clears at finish. Only a non-owning weak identity
  witness for the exact finishing task supports its one-shot completion binding,
  acknowledgment and proven-rollback retry; dead/different tasks cannot take over.

The original accepted constraints remain: one bounded slot/attempt, exact actual
handoff owner, original outer outcome-source identity plus worker transaction ID,
claim before first source write, candidate capture before result delivery,
known original commit/exit before cursor advance, unknown unresolved, no new
lease/task/scheduler or unsafe result transport. Actual run_sync receives the
sync UoW; its result boundary remains unchanged.

## Next execution boundary

The small bridge plus actual handoff mechanics is a staged, nondeployable
implementation package with real-owner/real-UoW tests and explicitly test-only
candidate writers. Those tests cannot prove canonical search source or audit
semantics. Mandatory constructor threading, real repository CAS/source writers,
actual workflow start/decision/finish/completion awaits, separate lifecycle/
restart owners and actual production composition remain required. Missing
integration must not be disguised with status=None, no-op repositories or fake
success proofs. Existing full workflow tests need genuine wiring before their
green state or producer coverage can be claimed.

Gate B source/policy remains unresolved; this contract changes no major policy.
The private module and handoff production edits have not yet been released.
Root is source-only while repository-read implementation owns sole Python/SQL;
do not start a second runtime or mutate that agent's repository/test files.
All Git/install/external/installed/major-policy holds remain in force.
