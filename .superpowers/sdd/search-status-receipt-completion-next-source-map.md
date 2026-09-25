# Receipt-backed completion — next source integration boundary

2026-09-23. SOURCE-ONLY investigation; no implementation release, runtime result,
independent final acceptance, D completion or Phase 1 readiness claim. Only this
new map was authored. No production/test edits, Python/imports, SQL execution,
collection/tests/statics, Git/external/process actions or children. The existing
writer remains sole runtime owner. Source anchors below are relative to this
worktree and matched the observed hashes in section 6.

## 1. Conclusion and controlling authority

Ordinary **already receipt-backed** successful answer finish and live-owner
close/completion are accepted mandatory producer integration, not wholly blocked
on consent policy. The next bounded package needs four real seams together:

1. A source-backed receipt-preserving cleanup `close_requested` transaction.
2. A real `mark_cleanup_complete_in_uow` transaction, driven only by the actual
   one-shot successful finish permit and designated finishing task.
3. Workflow/cleanup lexical await, exit, acknowledgment and post-finish failure
   handling; neither caller may discard the returned completion permit.
4. Exact completed-predecessor replacement in `start_in_uow`, so the same
   household can genuinely start B after A's completion acknowledgment.

The accepted repository blueprint sections 4, 6 and 10 explicitly specify these
seams, including terminal receipt preservation, completion revision advancement,
and replaceability only after cleanup_complete. The accepted private bridge
execution contract sections 2–6/8 and its root adjudication supply real owner,
original-UoW, cause-generation, claim and weak finishing-task witness rules.
These relevant sections were fully read, including rereading the initially
truncated blueprint section 10. The lifecycle-owner refinement report was read
in full: it is explicitly a **proposal**, not authority to adopt its lifecycle
batch, authorization ticket, consent parking or historical direct-owner design.

Scope is both existing receipt decisions: answered_with_citations -> answered,
no_accepted_public_sources -> rejected. No new audit, policy, phase, lease,
scheduler, cleanup task, public retry, generic owner issuer or history registry
is needed to implement these already accepted receipt-backed edges.

## 2. Current source and exact missing seams

### 2.1 Finish proof exists; its durable consumer does not

`operation_handoff.py:411–437` checks actual owner, asks `_prepare_finish`, checks
cleanup scope/setup state, calls genuine `OperationLease.finish_body`, then seals
and returns a finish permit. `status_writes.py:1028–1071` requires an acknowledged
terminal source, cleanup=false and current cause generation acknowledged; it
clears body authority and retains only the weak exact finishing-task witness.
`operation_lifetime.py:92–107` performs the real body release. A failure of that
release cannot supply a success permit.

`workflow.py:1305–1314` currently discards the finish return and returns the
answer. Normal successful receipt commit can therefore leave a sealed pending
completion attempt and no lease; bridge replacement remains blocked. The next
normal answer path must capture the exact permit, require it for this genuine
receipt result, write/commit/fully exit/ack completion in the same finishing
task, then return. Do not run finish a second time on a rollback retry.

The existing catch-all calls `handoff.failed`; that method at
`operation_handoff.py:439–447` requires a non-null lease/quiescence signal.
After genuine finish, completion failure/cancellation must use dedicated
pending-completion error handling, retaining the original permit/outcome fence
and preserving the original exception. Calling failed with lease=None, minting
a replacement lease, or converting completion failure into answer success is
not an accepted implementation.

### 2.2 Cleanup lacks its close acknowledgment and completion write

`operation_handoff.py:490–524` already synchronously fences body issuance,
records causes/scopes and owns the existing cleanup task. `_status_wait_attempt`
at :319–330 waits only the previous bound original's settlement and rejects
unresolved work. `_clean:582–635` drains, quiesces/resumes the existing body,
performs resource scopes, and calls finish in finally; it never writes an
authentic close_requested event and never consumes a returned completion token.
Consequently actual causes remain unacknowledged and receipt-backed finish
readiness fails even when resources were successfully cleaned.

`status_writes.py:217–248,742–760` already provides exact cleanup issuance;
:845–851 validates the saved cause set/generation atomically at worker claim;
:915–917 advances acknowledged generation only on known committed/full-exit
cleanup acknowledgment. `_candidate:387–418` preserves an existing terminal
receipt source through close and completion. These are usable real mechanics,
not a reason to fabricate candidates in a producer.

Required cleanup sequence: immediate actual close fence; drain only prior owned
originals before any new mutation UoW; obtain the exact transferred cursor;
issue/claim and commit/exit/ack the current-generation close event; complete the
required existing resource scopes and producer quiescence; repeat an actual
preservation event and new scope work if a newer generation arrived; recheck
generation/scopes synchronously; actual finish once; completion original and
ack. A scope that was successfully applied need not run again merely because
error -> cancel occurred in its existing narrow bucket, but the new cause
still requires its own durable generation acknowledgment.

Keep resource failure/release separate from successful completion. The current
unconditional finally structure must not publish CLOSED/completion merely
because resource release ran. Unknown/unexited source or status originals
remain pending, and no closer may close another task's original.

### 2.3 Repository receipt-preserving close and completion

`search_status_repository.py:679–721` currently admits only four active BODY
events. It has no completion method. Implement the accepted cleanup-owned
close_requested edge for authentic answered/rejected, not a general permission
to refresh arbitrary terminals. Claim before the first write; exact permit
event/kind/key/revision/source tuple and real native transaction remain required.
Reopen coverage, household pointer, current/index equality, canonical route,
real accounting and exact receipt using the existing :1252–1699 proof chain.
Keep terminal phase, validation=true, context_session=NULL and all source IDs;
advance current/index revision together once, with monotonic transition time,
cleanup_complete=false and exact affected-row counts. Record only the genuine
post-CAS candidate. No failed/interrupted/no_web fallback is permitted.

For `mark_cleanup_complete_in_uow`, require the exact finish-kind/event permit,
captured key/revision and receipt-backed terminal tuple. Claim once, reopen the
same proofs and both copies, CAS cleanup_complete 0 -> 1 while preserving the
terminal phase/validation/null session/receipt and finance, and advance both
current/index revisions exactly once. The route index has no cleanup_complete
column: synchronize its revision and preserved metadata, not a new schema flag.
Then record the real candidate with cleanup_complete=true and receipt tag/ID.
No caller boolean, disposition string, settled balance or public status DTO can
replace successful finish ownership. Permit session retains original admission;
do not demand that it equal the intentionally NULL terminal SQL session.

`status_writes.py:861–938` already acknowledges only matching original terminal
outcome plus full exit; a committed finish clears weak witness and retires the
slot. Its :940–961 retry branch permits same designated finish-token rollback
retry without re-entering body authority. Preserve unknown/incomplete fencing.
Committed lost delivery must not invoke the completion CAS again; keep its
known acknowledgment and immutable result. Any additional verification-only
completion read must use exact retained identity, never repair or latest-row
adoption. An automatic indefinite retry policy is not implied by this map.

### 2.4 Same-household next admission is a separate missing prerequisite

Even after real completion, `search_status_repository.py:315–319` unconditionally
rejects every existing current row. `start_in_uow:379–390` only CASes a NULL old
pointer. Bridge retirement alone therefore cannot produce genuine A -> B SQL
progress. Blueprint section 6 already requires the missing positive branch:
under B's authentic one-shot start claim, prove exact A terminal sources and
cleanup_complete=1, delete only A's replaceable current row, retain its route
index/route/receipt/accounting, allocate watermark+1 and CAS the previously
observed household pointer/watermark atomically to B. Preserve UUID conflict,
sequence-exhaustion and rollback rules. Incomplete, corrupt or active A rejects.
No data deletion outside that accepted current-summary replacement and no
watermark reset may be used to mint a convenient new owner.

### 2.5 Receipt-backed resource retention needs no removal capability

`SearchRouteTurnLifecycle.close_turn` at `route_authorization.py:559–590` uses the
existing unsent release/removal helper. Its classifier at :895–977 rejects
successful settled accounting as not proven unsent; :1011–1019 retains those
routes. The receipt-backed path must preserve that classification, not authorize
deletion because the process is closing. Reopen real receipt/finance proof in
the status transactions; do not treat this helper's skip as terminal proof.
`workflow.py:601–609` supplies real narrow turn dismissal versus wide registry
closure. Retain the existing reason/scope behavior and verify it with the actual
registry, lifecycle, outbox and accounting services.

This bounded path has no removable unsent target and needs no adoption of the
proposed lifecycle batch. Unexpected source/index/accounting damage must reject,
not become successful empty cleanup. Ordinary unsent current/legacy deletion
still needs its distinct accepted-owner integration and is not solved here.

## 3. What remains adjudication or separately held work

- Consent revocation's pre-entry authority-to-immediate-close race, proposed
  reversible parking, continuing subject scope and O(N) batch interpretation
  remain unresolved by this map. Do not import those proposals into live cleanup.
- `operation_handoff.py:453–485` sends no-lease/historical closes through ID-only
  `_direct`. That is not permission to mint new durable lifecycle/completion
  authority, reconstruct old records or update a replacement slot. Live exact
  `_Cleanup` authority is sufficient for the path above; historical/direct
  mutation needs its genuine outer-owner design separately adjudicated.
- A close arriving after actual finish has released its lease is not a new
  generation on the finished body: preserve the contract's invocation-local
  direct-close boundary and the sealed completion owner's exclusivity. If root
  wants such a direct invocation to cancel/reopen/retarget pending completion,
  that would need an explicit contract refinement, not an inferred shortcut.
- Gate B terminal audit/source, no_web/failure/interruption and audit-backed
  completion remain held. Receipt claim losing to close yields no receipt and
  must stay pending where those proofs are missing; do not force the happy
  receipt-backed package to invent their terminalization.
- Restart receipt-backed cleanup has an accepted distinct process-lease owner
  contract but still needs its own real integration; it cannot borrow a dead
  finishing task's token. Identified-user policy, profile destruction and
  installed readiness remain outside this package. Narrow success is not D or
  Phase 1 success.

## 4. Required genuine test families for this next package

Use one real composed graph/owner/native originals and real signed finance and
receipt producers; cover BOTH receipt outcomes in the positive chains. Existing
`test_search_status_bridge_transactions.py:467–520,1250–1315` demonstrates only
bridge/probe completion mechanics, not real completion SQL. Existing ordinary
receipt close test at `test_search_receipts.py:495–548` preserves actual resource
assertions and currently allows the genuine missing-D exception to propagate.
These tests must not be replaced by xfail, swallowed exceptions, fabricated
terminal candidates, status-row seeding or a fresh graph to escape pending A.

1. Full normal answer -> real finish -> completion commit/full exit/ack -> answer
   return. Assert exact terminal receipt, null session, v=true, cleanup=true,
   synchronized revisions, retired slot, cleared weak/raw-seal references, no
   extra provider/reasoner/settlement/receipt. No completion before real finish.
2. Receipt committed while live close owns cleanup: preserve terminal outcome
   through actual close CAS then resource cleanup/finish/completion. Use actual
   route retention and narrow/wide registry effects; keep byte-for-byte receipt,
   reservation/call/ledger/consume-marker and expected outbox preservation.
3. Close versus receipt claim: before claim rejects the receipt and leaves its
   no-receipt pending obligation explicit; after claim allows exactly one genuine
   receipt commit, drains original exit/ack, then transfers its exact revision to
   receipt-preserving close. Suppress private answer delivery after closure.
4. New cause before cleanup close claim invalidates the exact old token; settle
   a bound original before new selection. After claim, allow its genuine commit
   and require a subsequent preservation acknowledgment at the new generation.
   Include error -> cancel in one narrow bucket, newly added wide scope, and
   duplicate requests. No event/revision refresh on the losing token.
5. Resource failure, setup/fallback failure and actual finish_body failure produce
   no completion permit/SQL or replacement. Preserve original errors and opaque
   secondary notes; no fake quiescence while provider/worker/body still runs.
6. Completion first/second CAS failure rolls back both copies; complete original
   rollback permits exact same finishing-task/token retry without a second
   finish. Wrong task/copied token/dead witness/stale key or revision reject.
7. Actual commit cancellation/lost delivery, worker cancellation, partial entry,
   incomplete exit, unknown driver outcome, exit/aclose/ack secondary failures:
   assert real native outcome and complete-exit sequencing, preserved primary,
   no duplicate completion/re-signing, and no B while unresolved. Do not fabricate
   TransactionOutcome or acknowledge from another task.
8. A -> B on the SAME household/graph: B denied before completion exit/ack; after
   it, genuine next admission increments sequence and replaces only current A.
   Keep A's signed receipt, full financial chain and terminal index intact; old
   A start/receipt/completion tokens cannot mutate B. Fault A proof and B pointer
   CAS to prove no allocation/reset/replacement on corruption or rollback.
9. Repository adversarial cases: missing/tampered receipt, missing index/route,
   unequal current/index revision, wrong sources, cleanup already complete,
   nonterminal/unsupported audit variants, backwards time and duplicate callback
   reject without source repair. Public status remains read-only throughout.

## 5. Next actionable boundary

Root can prepare/release an explicit receipt-backed completion integration wave
under the already accepted contracts, with mandatory repository/producer/
composition wiring and the above genuine RED/GREEN families. Decide the narrow
private placement of cleanup/completion lexical writer methods in that brief;
do not introduce a generic callback broker or optional production writer. Keep
normal answer completion and actual live receipt close separate entry paths to
the same required completion semantics. Include positive predecessor replacement
in acceptance, not a later optional convenience. Root/independent review still
owns release, test evidence and reconciliation with the rest of D.

## 6. Observed SHA-256 identities

Production receipt/status/workflow files below match freeze1 observations; this
new report is not a new whole-wave freeze. Read-only hashes, not runtime evidence.

```text
b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10 .superpowers/sdd/search-status-task3-repository-blueprint.md
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f .superpowers/sdd/search-status-private-bridge-execution-contract.md
c6deab2ec244f33bfae14fd047eea94d38b8873f262fe45363c193d0ce57abf4 .superpowers/sdd/search-status-private-bridge-contract-adjudication.md
f495da8ab8ea81843b37aad827ad9cd67141d2ba886b49c3f96e8ac7da2a437c .superpowers/sdd/search-status-private-bridge-contract-acceptance.md
c17e3fc74704a2c43163331dc3f4e20701e76b473804dc5805b3d6bfe9b2dba5 .superpowers/sdd/search-status-lifecycle-owner-refinement-report.md
15f096c1f185c8f5c3ae3548953f48860ce90f4eb0f424ddda8fe3967f9e35b0 apps/core/src/tuntun_core/services/search/operation_handoff.py
4a098186161e55d29aaf5ed759908d7c987b134f368f3521bee90f00529f2dcc apps/core/src/tuntun_core/services/search/workflow.py
505ab5927f98bbbf184b48389b53fae08673e9ef3e9ea68baac872b773777682 apps/core/src/tuntun_core/services/search/status_writes.py
f634038efbb122626abba4b0d5c33a34122ce05e57bb4f3847538ed1ee4ff437 apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba apps/core/src/tuntun_core/services/search/route_authorization.py
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c apps/core/src/tuntun_core/services/search/receipts.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
733178ac1f90fe2bb1c4f9a07726fed33d6c973aa54c85c6582f11162adde180 tests/integration/search/test_search_receipts.py
abc06374939b8574b2334dea38d39eabb1536120e49e596f905e0a2c77982632 tests/integration/search/test_search_status_bridge_transactions.py
```

Authorship disclosure: this investigator prepared the earlier original receipt
caller migration; its cited failing ordinary-close assertions are source context,
not independent acceptance of that authored preparation. Root/lane B owns its
independent review. No existing held artifact or transferred file was changed.
