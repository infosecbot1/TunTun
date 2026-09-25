# Startup ownership continuity — independent source review

## Spec compliance

**Compliant with the accepted seven-path task plan.** Reviewed the complete task
plan, runtime source audit, plan preflight, main Task 5 step 2 and Appendix D,
restore-target-binding and fresh-Mac acceptance artifacts, complete new adapter
and test module, and the exact five existing-file beforeimage deltas. No
applicable AGENTS.md was found in ancestor paths or the repository inventory.
The requesting-code-review skill/template informed this independent review.

HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`. The five saved beforeimages
match their SHA-256 manifest. Final seven-file manifest verification returned OK
for every path; the reviewed adapter is `3296d5614e1c4bad48a8f5d159aaf028075f6cba9a4ef1952c05d20eabb8779c`
and new test module is `8c6d35fd3ec5b3604cabb7ad570b27d437335a864e0407a0e591a75595ace3ba`.
The complete remaining hashes are recorded in
`startup-ownership-continuity-task-final.sha256`. Review uses the dispatch
beforeimages and new-file contents, not the dirty branch's HEAD diff.

- **Original lifetime and authority order:** adapter lines 85–119 require the
  preceding original's complete terminal release, assign the new original to
  the already registered lease before entry, retry that exact original, and
  preserve its first error even when a later close succeeds. `_decide` awaits
  this entire boundary at line 130 before authority at line 148, and consumes
  verified records in a separate inspection at line 154. Positive preservation
  occurs only after that inspection also terminates. No adapter path closes
  the shared factory or disposes its engine.
- **Actual target on every original:** `_observe` line 51 always invokes the
  accepted target checker. Its dependency in `restore_ownership.py:40` checks
  the exact active UnitOfWork, captured native/wrapper/guard, actual main path,
  and qualified path revalidation. The negative helper independently invokes
  that checker on its projection original; the first inspection's evidence
  is never reused for a later connection.
- **Terminal cause and positive evidence:** adapter lines 127–143 preserve an
  existing valid marker and fence terminal SQL with its existing closure ID
  and mapped reason before reading positive files. Lines 154–156 preserve
  terminal SQL discovered during positive validation too. Exact canonical
  scope/digest and accepted no-history validation run in the same transaction
  at lines 55–71. Only expected PermissionError denial in that latter check
  becomes `exact=False`; other errors propagate through the failure fence.
- **Fail-closed policy:** malformed current SQL uses the strict parser; only
  absent ownership tables use the frozen legacy classifier. Missing or
  unverifiable positive evidence cannot mint records or restore eligibility.
  Authority exceptions still produce the Appendix D permanent inconsistent
  denial (lines 144–153); BaseException/cancellation reaches the outer failure
  path. No new authority-unavailability retry policy was introduced.
- **Retention before fallible callbacks:** lines 110–111 set both lease denial
  and the factory's direct denial slot before quarantine validation or notes.
  The strongly registered lease retains the exact original and factory.
  Accepted `_PositiveLease` quarantine semantics stay intact; only its note
  call is guarded (`deploy/installation_ownership.py:103`). Post-unlock and
  unknown-prebind incomplete originals cannot be mistaken for terminal ones.
- **Exact primary and negative bridge:** adapter lines 171–182 remember the
  decision primary before best-effort fencing and preserve it across a
  separate lease-exit failure, including hostile notes. An exit failure after
  a successful decision also prevents projection. A durable fence precedes
  release of the inspection lease; the accepted projection helper reacquires
  its own lease and does not overwrite existing marker identity or terminal
  SQL cause (`restore_ownership.py:project_restore_closure_in_tx` and
  `installation_ownership.py:close_ownership_in_tx`).
- **Narrow composition:** the shared locked-record verifier at deployment
  lines 466–480 reuses existing immutable-record verification while leaving
  public ready-check SQL readback unchanged. The neutral callback runs after
  restore/stager cleanup and before deletion/results (`recovery.py:395–409`).
  Production always supplies the configured path and existing shared factory
  (`container.py:2860`); the adapter constructor only validates/stores inputs.
  Fresh-Mac boundary composition and broader lifecycle admission are preserved.

## Strengths

The new tests use real temporary migrated SQLCipher targets and issued synthetic
installation records. Terminal cases explicitly observe zero positive/authority
reads; the positive case checks terminal original retirement and a free SQL writer
lock while the installation flock remains held (`test_ownership_reconciliation.py:108`,
`:196`). Wrong and switching target tests exercise real routed openers (`:921`,
`:963`), not fabricated row results.

The fault matrix covers both transient inspection stages (`:1083`), native-close
quarantine with validator failure and exact ordinary/cancellation/hostile-note
primaries (`:1190`), post-unlock release (`:1323`), delegated context exit (`:1386`),
uncaptured prebind native retention (`:1470`), and two real task cancellations
while a bounded worker gate holds the original (`:1538`). The latter distinguishes
the first cancellation message and ensures terminal drain; exact cancellation
object identity is separately checked at the caller-boundary fault seam.
Finally blocks preserve sticky denial and registry state while completing only
fixture-owned physical cleanup. Unknown natives use the independently recorded
constructor identity/thread without changing production capture qualification.

The added container test is construction-only, checks exact bound callback/factory
and configured path identity, and never invokes the callback against its separate
fixture engine (`test_production_container_wiring.py:1572`). Existing deployment
test changes are limited to the planned hostile-note parameter.

## Issues

### Critical

None found.

### Important

None found.

### Minor

No new actionable source finding. The inherited LangChain deprecation warning
remains visible in the supplied test output and is already tracked outside this
bounded task.

## Evidence and recommendations

This reviewer ran no Python, Node, tests, linters, native/installed queries,
network, or other delegated runtime. Read-only source, hash and diff commands
were used; this review artifact is the only reviewer write. ROOT owns runtime
and final acceptance.

The worker's supplied raw response records support its finite result claims:
final new matrix 62 passed (`7b71fb`, closing session 54731); wiring/contracts
3 passed (`d9716a`); positive compatibility 5 passed (`41ec6e`); restore compatibility
9 passed (`ab13ac`); hostile-note parameter cases 2 passed (`678b3d`). Ruff check
`1806fb`, format check `86c2bc`, and strict mypy `42c521` record exit 0. These are
reviewed worker records, not independently executed reviewer results.

The raw package retains the meaningful hostile-note RED (`593b4a`), lease-exit
RED (`5a8343`) and GREEN (`f068ef`), and explicitly labels the missing-module API
RED. Earlier six fixture failures are retained and explained; final source
correctly accepts concrete SQLAlchemy/Pydantic/OSError errors and separately
counts three adapter closes versus four native close attempts. Subsequent
formatting combines equivalent conditions and sorts imports without altering
the reviewed decision/lifetime semantics. The final manifest was checked after
these corrections.

Proceed with ROOT's already planned independent finite verification and acceptance.
No source repair or broader policy change is requested by this review.

## Assessment

**Ready to merge? Yes, on the reviewed source/spec merits, subject to ROOT's
required final verification and acceptance; this does not authorize Git writes.**
The frozen implementation preserves the accepted lifetime, target-binding,
terminal-first and permanent-negative contracts within the seven-path scope.
It provides no setup/recovery authority, installed-readiness claim, or whole-Phase-1
completion claim.
