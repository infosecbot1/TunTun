# Private bridge / actual handoff — independent implementation review

2026-09-23. Source-only review of the frozen, explicitly staged mechanics
package. No tests, imports, collection, compilation, SQL, static-analysis runtime,
process inspection, Git mutations, production/test edits or child agents were
performed. This report is the only reviewer write.

## Verdict

**C0 / I0 / M0 within the released mechanics scope.** Spec alignment and scoped
code quality: PASS. No confirmed actionable implementation defect was found in
that scope. The actual repository/source writers, production composition,
lifecycle preflight and recovery are not implemented by this package; this is
not production readiness, a whole-branch approval or full Task 3 acceptance.

The late direct-close path described below is a concrete integration obligation,
not evidence that all close paths already satisfy the required transaction
ordering. The accepted contract explicitly defers that lifecycle wiring. A
production acceptance claim while that path remains uninstrumented would be
incorrect even though the bounded mechanics review passes.

## Frozen inputs and review coverage

Read the complete implementation brief and complete 729-line execution contract;
read the complete current implementation report, including historical failures,
interruptions, final gates and runtime handback. Also read the contract acceptance
and independent contract rereview. Treated author claims as claims, not substitute
proof for the source review.

Read all 2,922 lines of the scoped patch, in complete chunks 1–510, 511–1050,
1051–1560, 1561–2080, 2081–2560 and 2561–2922. This includes the actual handoff
delta, all 820 lines of status_writes.py, all 302 unit-test lines and all 1,432
bridge integration-test lines. Subsequently read the full actual 522-line handoff
to connect changed methods to its unchanged cleanup wrapper/fallback/join code;
re-read status_writes.py:570–820 with source line numbers for claim, acknowledgment,
retry, suspension and finish relations. Re-read contract/report ranges when a
combined tool result was truncated. No unrelated repository crawl was used.

Exact verified input SHA-256 values:

- Implementation brief: `882e6424b771dbc58c20c791945a34d632382f78557c4910c9a51c45172f7349`.
- Execution contract: `ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f`.
- Scoped patch: `0788a93b5590500e566494b50205d0ab6964203026877767d1e1cb3fe51b58b6`.
- Frozen manifest: `4a3f2c219266d582be24bbd23e9ad75e8992e6b23b007b51fe48e761cd5cba65`.
- Final author report: `3021af7a0f26a6dbca99fd81a0688e3751a34567d3a2540456efb70ce9bce02d`.

Independently ran the read-only manifest verification twice; all five paths
matched both times, including after the substantive review. No source drift:

| Frozen path | SHA-256 |
| --- | --- |
| apps/core/src/tuntun_core/services/search/status_writes.py | `21962398937721b8b32e90f87baa2bff7cebc6bb3615f36889fa934caf7b494b` |
| apps/core/src/tuntun_core/services/search/operation_handoff.py | `571bc988679e13287d9df67076d5e3e41befff1f342ba647275d1226bdecbc20` |
| tests/unit/search/test_status_writes.py | `23a08b9ecedcf7d07f877163908a70461e19aafad01df99480407c129fca325e` |
| tests/integration/search/test_search_status_bridge_transactions.py | `c80758a5a4a75a6f2c7c76e1f2b236e108544561388953616c98b2bce7190ddc` |
| tests/integration/search/test_search_operation_handoff.py | `ea06d4f98218938476f59ae28944ed5d960e3ae7c3e3c0cddd5756084608f0e8` |

The patch baseline is the preserved dirty-before handoff e6907c69, not HEAD~1.
No Git operation was needed to review that explicit patch. The unchanged facade
test hash is evidence that its expectations were not weakened by this package;
the entire unchanged facade suite was not independently source-reviewed here.

## Concrete strengths and contract trace

1. Actual admission/body identity is enforced at handoff.begin/check, including
   lease unwind on failed slot initialization. publish_plan rejects unresolved
   bound work and rollback rescue before actual suspension; answer grants the
   new body task only after the real lease resumes. Possession of a copied record
   or equal-looking permit does not confer authority.
2. Bind retains the original accessor itself and its active transaction ID.
   Worker claim checks a separately read active worker outcome before mutation,
   admits exactly once and uses require_claim for continuation. Outcome accessors
   and candidate primitive validation run outside the slot lock. The worker
   path has no current_task, lease operation, asyncio wait or retained sync UoW.
3. Candidate recording precedes callback return. Acknowledgment reopens the
   retained original, then rechecks attempt/original identity under the lock.
   Only commit plus complete exit installs the cursor; rollback leaves it
   unchanged. Unknown, incomplete exit and missing committed candidate remain
   fenced. Same-token rollback retry does not regenerate operation identity or
   refresh an expected revision. Tests cross run_sync with None, not private
   candidates, keys, outcomes or handles.
4. Close retains all six actual causes in two scope buckets. Atomic worker claim
   checks the selected cleanup event and captured generation. New pre-claim
   causes revoke unclaimed work while retaining a bound original for settlement;
   post-claim cause changes preserve the admitted candidate/outcome. Subsequent
   close_requested acknowledgment advances the captured generation without
   rewriting a committed failed or receipt terminal result.
5. Actual _clean waits the bounded prior attempt before its first route cleanup
   call. It retains existing producer-quiescence and cleanup-owner/fallback
   safeguards. Resource scopes are marked applied only after success. Missing
   terminal proof or resource failure releases the lifetime without minting a
   successful completion permit and preserves the pending status fence.
6. Finish checks terminal source-tagged cursor, cause acknowledgment, scope
   success and absence of a bound attempt, then seals only after real finish_body
   returns. The completion permit has one weak exact finishing-task witness;
   another/dead task cannot bind, acknowledge or retry it. Affirmative rollback
   reuses that permit without repeating finish. Successful completion retires
   the slot and clears its retained references; unresolved work is not evicted.

## Findings

- Critical: none in the scoped mechanics implementation.
- Important: none in the scoped mechanics implementation.
- Minor: none requiring a correction to the frozen implementation.

## Cannot verify / mandatory cross-task obligations

**Late direct close must receive real lifecycle preflight.** At
operation_handoff.py:340–359, a matching record with lease=None bypasses _request
and _status_wait_attempt and proceeds to _direct. That includes the interval
after finish has sealed its permit but before completion acknowledgment, and a
failed finish with retained unresolved status. _direct calls the actual route
lifecycle, whose route_authorization.py:553–584 opens its mutation UoW at :559.
There is currently no pending-slot drain on this path. Replacement fencing in
begin/close protects the record identity; it does not fence this resource UoW.

The SQL writer lock does not close this gap. In
async_unit_of_work.py:268–292 the original can release that lock before result
source release and exit_complete. A failure in that last release leaves recovery
with the original task, while another transaction can acquire the writer lock.
An unknown exited outcome similarly does not become safe because SQL entry is
available. This establishes a source-level ordering gap, not a reproduced
deadlock or a demonstrated financial/source corruption.

Contract §5 explicitly says late direct close uses its own lifecycle transaction;
§6 specifies the separately authorized preflight before route lifecycle entry;
§7 explicitly leaves lifecycle source fencing unimplemented. Accordingly this
belongs to that required next integration, not to a claim that the current
bounded _clean drain is defective. Do not activate production before covering
this route. Required regression: hold a real completion original before full
exit/ack, invoke close on the same lease-less record, and assert no competing
resource UoW entry. Repeat after writer-lock release but failed final ownership
release, and for unknown outcome. Only the designated original owner may recover
its UoW; a genuine lifecycle owner must maintain its fence through later entry
and same-transaction source/authorization revalidation. No target-ID authority
shortcut or new cleanup task is justified by this gap.

**Actual _clean terminal/completion orchestration remains absent.** The ordinary
_clean does not issue repository terminal writes or await the completion token.
Its resource-only cleanup therefore cannot establish durable success. The
_ScriptedCleanup fixtures prove existing cleanup-task ownership and the bridge's
generation/candidate mechanics; they replace this production method and cannot
prove its future transaction placement or source removal. Keep actual resource
drain/fallback/scope tests and add real repository terminal/completion integration
in the next package.

**Source authenticity and Gate B remain unproved.** Probe INSERTs and explicitly
constructed receipt/approved_audit candidate values are mechanics fixtures only.
The private facet's restricted API is not authentication of arbitrary Python
objects. Real repository CAS, canonical accounting/receipt checks, mandatory
claim-before-source-mutation coupling and trusted composition must authenticate
these values. No_web/failure/interruption cannot use these fixtures as approved
production audit proof. Lifecycle/removal/restart permit issuance remains closed;
the unused source-fence record is not authorization.

**Producer completion/error ordering must be composed explicitly.** Real owners
must acknowledge their original and perform any same-owner aclose recovery
before yielding body authority to failed/suspension/cleanup. Clearing body task
authority cannot transfer an entered UoW to cleanup. After actual successful
finish, a later completion failure needs its dedicated pending-completion path;
the old failed() lease assertion is not a valid recovery path. Workflow needs
mandatory start/decision/source/completion awaits and the shared process epoch.
Committed-start verification is still a separate read-only repository path,
never permission to rebind or allocate from the saved token.

## Focused unchanged dependencies and evidence limits

Read only these unchanged dependencies to resolve named risks:

- privacy/operation_lifetime.py:1–125: actual lease task affinity, suspend/resume
  transfer and finish semantics; the bridge does not replace those checks.
- transactions/protocols.py:1–84 and status_lifecycle.py:1–150: exact validated
  outcome/key primitive types and source protocol boundaries.
- sqlcipher/unit_of_work.py:55–215: outcome ID/state, conservative unknown commit,
  affirmative rollback and actual connection close semantics.
- sqlcipher/async_unit_of_work.py:110–145, 200–235 and 260–465: retained original
  outcome, owning task, actual worker input, full exit and same-owner recovery.
- search/route_authorization.py:535–595 and search/workflow.py:780–840: concrete
  late-close transaction entry and missing mandatory facade composition.
- Accepted repository blueprint:980–1060: denied reservation stays deciding,
  terminal preservation and event/source/finish ordering. The bridge's two
  permitted bind_reservation result phases match that distinction; the actual
  repository must verify which phase its real source permits.

Author reports final combined gate 46747:108 passed/1 inherited warning; facade
4973:39 failed/4 passed/1 inherited warning, all 39 at the missing required status
argument in workflow.py:795. Root separately informed this reviewer its fresh
combined gate 41447 terminated with108 passed/1 warning. These are attributed
runtime observations, not tests run by this reviewer. Reported Ruff/checkformat
and mypy pass results retain the inherited platform-config notes.

Historical report warnings remain relevant: two authorized exact-session
interruptions followed test teardown stalls; some early failures were missing
boundaries rather than isolated behavioral RED; candidate-shape cases lack
individual behavioral-RED history. The current source tests contain substantive
assertions and real adapter/barrier mechanics, but source inspection cannot
retroactively prove every claimed TDD sequence or replace runtime observation.

The narrow mechanics package is suitable for controller acceptance and the next
mandatory integration work. Its facade regression, uninstrumented late lifecycle
path and missing authentic source/recovery chain prevent any broader completion
or readiness conclusion.
