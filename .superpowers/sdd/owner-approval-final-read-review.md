# Owner approval final read/UI review

## Scope and recommendation

Reviewed the complete original-before-copy-relative read/UI packet, not merely
the Task 6 local delta. Authoritative root:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
All source references below are current files relative to that root.

**Spec Compliance: Changes requested.** The read/UI production chain substantially
implements the accepted model, but the required failure-safe async gate cleanup
has one Important defect affecting two tests. The writer review's direct-enrollment
and prepared-replay concerns also prevent a whole-increment acceptance recommendation.

**Quality: Changes requested for I1.** Production boundaries are explicit and
well-separated; the tests are broad and source-backed. A failure in either of two
race tests can nevertheless strand the actual factory lock and hang teardown.

**Critical: 0. Important: 1 local finding, plus 2 cross-group concerns carried for
root adjudication without duplicate counting. Minor: 0 new findings.**

Recommendation: hold final source/offline acceptance until I1 is corrected and
independently verified, and the cross-group producer/replay concerns are resolved
or source-backed adjudicated. The completed frozen-candidate regression is strong
evidence, not a substitute for the missing failure-path witness. No installed,
home-system, live integration, or full Phase 1 acceptance is implied.

## Important I1 — canceled pre-exit test gates can strand the factory lock

Locations:

- `tests/integration/storage/test_owner_approval_views.py:956`: the wrapper in
  `test_full_projected_pending_deadline_gates_empty_filtered_publication` awaits
  `release.wait()` at line 958 before delegating `original_exit` at line 959,
  without exception-safe delegation.
- `tests/integration/storage/test_owner_approval_views.py:1516`: the reader branch
  in `test_queued_contender_waits_for_real_exit_but_can_run_before_public_return`
  awaits `allow_exit.wait()` at line 1523 before delegating at line 1524, likewise
  without exception-safe delegation.
- Their protecting finalizers release the events and immediately call
  `_finish_pending_tasks` at lines 987–989 and 1561–1564. That helper cancels each
  remaining task synchronously at line 218 before its first suspension at line 219.

Concrete failure sequence: the reader is parked in the pre-exit gate; the parent
test encounters a timeout, an assertion failure before `allow_exit.set()` (for
example the contender invariant at line 1546), or another primary exception.
Its `finally` calls `Event.set()`, which schedules the reader to resume but does
not itself yield. `_finish_pending_tasks` then cancels the still-pending reader
before it resumes. The reader receives `CancelledError` in the gate await, skips
`original_exit`, and is gathered. This is not repaired by the reader's already
completed rollback.

The unchanged real implementation confirms the consequence:
`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:405` rolls back
SQL but does not release terminal ownership. Real `__aexit__` at line 433 calls
`_finish_exit` at line 277, which closes the sync UoW and invokes
`_release_terminal_ownership` at line 258; only that path releases the factory
transaction lock at line 269. The surrounding unchanged fixture always calls
`factory.aclose()` at `tests/integration/storage/test_owner_memory_mutations.py:223`.
Factory shutdown waits to acquire that same lock at
`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:645`, and
`aclose` shields/waits for shutdown at line 664. The canceled owner cannot release
it afterward, so teardown can wait indefinitely and obscure the original failure.

This contradicts the explicit always-delegate-real-exit requirement in
`.superpowers/sdd/owner-approval-reader-implementation-brief.md:430` and
`docs/superpowers/plans/2026-09-21-owner-approval-read.md:1025`.

Smallest correction: make both pre-exit wrappers always invoke the saved real
exit in the same owning task, including cancellation/gate failure; preserve the
primary error and attach a cleanup-error note rather than replacing it. The
existing dedicated cancellation wrapper at
`tests/integration/storage/test_owner_approval_views.py:1155` already demonstrates
the intended pattern. Add a forced failure/cancel-before-release witness that
proves real exit completes and the same factory can be reacquired/closed without
losing the primary error. Merely yielding after `Event.set()` is not a robust
substitute for exception-safe exit delegation. No test was run by this reviewer.

## Cross-group concerns

### X1 — direct enrollment acceptance is invisible to the reader

Writer review identified the retained production
`EnrollmentMutationCoordinator.request/cancel` route at
`apps/core/src/tuntun_core/services/identity/enrollment.py:411` and its direct
grant-consume/operation/commit path at line 428. I inspected those unchanged
methods for this named risk. They do not perform the action coordinator's
source transition/decision-evidence hook.

The reader does not independently detect a newly created enrollment on that
path: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py:430`
derives original grants and enrollment IDs only from signed decisions, including
create grants at line 436. The snapshot loader selects enrollment rows only by
those exact result/cancel IDs and signed create grants at
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py:344`.
An otherwise-pending staged action without a decision therefore has no create
grant/result association to select; the reader can project it pending despite a
directly accepted enrollment. An open prepared row does not add a grant because
its grant fields remain null. This is a producer coverage concern, not grounds
to broaden the reader to infer human acceptance from mutable workflow state.
Root should resolve the actual producer path and add its end-to-end witness.

### X2 — prepared replay bypasses the history hook, but GET does not launder it

Writer review identified the unchanged executed-prepared early return at
`apps/core/src/tuntun_core/api/mutations.py:409` and the external-pending durable
receipt shortcut/commit at line 435. I inspected those branches: both return
before the normal `_actions.execute_in_uow` delegation at line 457. Existing
proposal/receipt validation there is not verification of the original approval
decision event.

The read side still fails closed: full history authentication/source comparison
is mandatory at `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py:512`,
receipts require an associated decision at line 905, and executed/external-pending
prepared rows require a decision at lines 935 and 944. Thus missing/corrupt history
is not made valid by GET. The mutation replay bypass remains an end-to-end
integrity concern for the writer/root review, including the branch that writes
prepared execution state. No new runtime reproduction was attempted here.

## Resolved apparent deviation — candidate batch size

The original design at
`docs/superpowers/specs/2026-09-21-owner-approval-read-design.md:220` and plan at
`docs/superpowers/plans/2026-09-21-owner-approval-read.md:115` name 128 physical
candidate batches. Current stage 1 instead materializes a bounded source query
with combined limit+1 at
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py:215`.

This is covered by the later exact, root-released snapshot implementation brief,
read in full for this discrepancy:
`.superpowers/sdd/owner-approval-snapshot-implementation-brief.md:177` explicitly
requires first source max4097 and second source `4096-first_count+1`, while its
lines 183 and 212 require 128-ID evidence batches and 128-row support keyset
pages respectively. The implementation follows that adopted detailed release.
Candidate overflow is checked before converting/emitting a prefix; support
continues past duplicate pages to detect the first unseen row over the ceiling.
No batch-size defect is retained in this review.

## Spec compliance and quality trace

- **Complete logical model and integrity.**
  `owner_approval_history.py:361` authenticates complete candidate/evidence sets,
  rejects unsupported format 0 rather than silently dropping it, compares signed
  original source metadata, validates chronology and available support, and keeps
  retained proof separate from current authority. Unsupported memory versions are
  not collapsed into version 1. `api/owner_approval_projection.py:73` verifies the
  whole already-authenticated value before folding; exact memory references and
  full draft-commitment equality govern dedup. All five kinds are covered by the
  closed action vocabulary at line 56; enrollment creation/cancellation and
  independent memory delete/export remain distinct. The state selection at line
  138 gives accepted decisions precedence, closures before deadline become closed,
  and equality at the original deadline is expired. No current policy backfill.
- **Private-body exclusion and bounded metadata.** Explicit scalar SELECT lists
  in `owner_approval_snapshots.py` exclude action bodies, memory ciphertext/content,
  labels, reasons, private claims and enrollment templates. Signed metadata
  envelopes are bounded and verified outside the worker; body fields are not
  hidden selectors or count inputs. Reached support retains wrong links for
  verification rather than using joins to discard them; missing independently
  purged support does not erase a retained signed decision.
- **Authority and publication.**
  `adapters/sqlcipher/owner_approval_views.py:390` snapshots caller inputs, uses the
  actual sole-owner authority and same exact factory, performs both scalar stages
  and repeated current assessment in one rollback-only UoW, and calculates pending
  boundaries from the full projected set at line 454 before filters/cursor/limit.
  Explicit rollback at line 493 is followed by actual async exit before issuance;
  final synchronous clock/context/deadline/model checks at line 536 include newly
  minted expiries. No await occurs inside the final publication segment. Ordinary
  later route authentication remains separate, not an HTTP atomicity claim.
- **Current hint is not mutation authority.** The body-free assessment at
  `owner_approval_views.py:603` requires actual current child/guardian profile and
  exact signed current consent, matches captured metadata, and grants only a
  presentation hint. Stale but well-formed authority leaves retained history
  visible and non-actionable; malformed reached facts fail rather than look absent.
  `local_memory.py:487` selects only admission metadata; its separate captured
  authority metadata loader at line 698 does not open the private draft. Actual
  resolver body/MAC admission remains distinct. The locator tests at
  `tests/integration/storage/test_owner_approval_locator_compatibility.py:339`
  expressly deny the former guardian owner and another adult; reader stale
  status/guardian/generation/consent tests preserve that distinction.
- **Stateless token and pagination contract.**
  `owner_approval_tokens.py:115` uses the exact action-parameters material with
  distinct HKDF purposes, closed fixed binary formats, authenticated scope and
  filter/order binding, bounded opaque handle/cursor lengths, exact pending and
  target-presence flags, and version 1. The reader supplies min(five-minute,
  session, pending deadline) expiry, historical tokens omit historical deadlines,
  and full-set sorting/filtering/dedup precedes limit+1 selection. Codec tests
  cover wrong context/purpose/filter, tamper, absent versus zero UUID, and bounds.
- **DTO/client/UI parity.**
  `api/owner_admin_dtos.py:203` and
  `apps/admin/src/api/owner-console-client.ts:1897` agree on closed lifecycle,
  nullable original review time, review/deadline ordering, and all four neutral
  unavailable bands. Count mapping at `owner_approval_views.py:121` is
  None/unavailable, 0/none, 1/single, 2–9/few, 10+/many; current producer scope is
  1/None and storage impact unavailable. No display widening changes domain
  risk/assurance. Finite safe summaries at `apps/admin/src/app.tsx:1617` use a
  generic fallback, never arbitrary raw summary text; typed EN/HI maps cover
  lifecycle and band vocabulary. Buttons at line 1704 still require the exact
  pending memory guardian-review hint plus existing capability/freshness checks;
  risk/step-up copy alone cannot grant mutation authority.
- **Exact assembly and neighboring readers.**
  `bootstrap/owner_read_views.py:70` requires key-object identity and binds only
  the approval reader at line 197. `bootstrap/owner_mutations.py:133` constructs
  shared verification/token material. The packet preserves the fake installed
  app-composition fixture byte-for-byte. Four neighboring HTTP changes are the
  same mandatory dependency keyword/import only. The runtime fixture's former
  format-0 pending approval is removed rather than fabricated into authenticated
  history, retaining unrelated corrupt FACE-consent/Overview failures. Search,
  status and audit unavailable bindings are preserved.

## Focused unchanged-interface checks

Only named-risk unchanged interfaces were followed; this was not a whole-repo
review:

- `services/auth/owner_passkeys.py:345`: real sole-current-owner uniqueness,
  household/generation/profile-version revalidation on the exact factory.
- `services/identity/consent.py:145` and `:590`: exact latest-assessment fields,
  receipt authority verification, authority-changed versus malformed semantics,
  and `next_change_at` handling.
- `services/memory/child_authority.py:1` plus the targeted `local_memory.py`
  loaders described above: closed captured metadata without using the hint as
  private-body authentication. The memory reviewer separately traced the sole
  direct-self expiry-with-grant path; child expiry rejects before mutation and
  revocation closure paths clear grant fields, resolving the apparent actor/grant
  discrepancy in history support validation.
- `api/owner_reads.py:450` and `api/routes/owner_reads.py:335`: exact result-type
  enforcement and ordinary final request revalidation remain unchanged.
- `tests/contract/test_dependency_direction.py`: the projection's API-to-adapter
  import does not violate the actual domain/services/workflows direction rule.
- `async_unit_of_work.py` ownership/rollback/exit/shutdown and the real memory
  harness teardown were read specifically for I1; enrollment and mutation replay
  branches were read specifically for X1/X2.

## Packet, provenance, and verification evidence

Read in full: final review brief; owner-approval read design; complete read and
display plans; root plan adjudication; reader implementation brief; and later
snapshot implementation brief for the batch-size adjudication. Inspected the
base-map provenance and did not treat HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09` as the dirty baseline.

The entire `owner-approval-final-review-packets/readers.diff` was read through EOF:
34 entries, 12,257 raw diff lines plus packet headers/separators (12,437 physical
lines). SHA-256:
`280f2a84b389ecbd3284d7fd414172848335f5ae20d101421410af38527b378b`.
Coverage: 7 frontend files; 8 production reader/DTO/projection/composition files;
OpenAPI plus 3 contract tests; 4 storage integration modules; byte-unchanged
app-composition plus approval HTTP and 4 neighboring HTTP modules; 5 unit modules.
No entry was omitted. Truncated display ranges were reread with bounded slices.

Independently checked the frozen 95-path manifest and all 95 hashes: all matched.
Manifest SHA-256:
`d4597324fa4ecfb52bcb41ebb6626291648b054410c6ba83ce6423ad681c626e`.
Base-map SHA-256:
`1f101e95fe50eea4a9694ff45d942702deef50ef6ed8c23ec08702514ab7b875`.

Read root's updated `owner-approval-root-final-verification.md`, including its
literal commands and collection-partition explanation. It records terminal
Ruff/format 87, strict mypy 36, and OpenAPI parity passes. The required 66-module
test union ran as 65 modules at session 13880, terminal `a44971`, exit 0:
2808 passed, 2 warnings; plus the colliding memory unit module at session 27266,
terminal `6e7252`, exit 0: 36 passed, 1 warning. Total 2844 cases across all 66
modules. The warnings are the disclosed external LangChain deprecation and an
intentional adversarial forged-UUID Pydantic serialization warning. No LIVE result
is represented as passing.

Frontend evidence is scoped reuse from the fully read final frontend verification
report: 484 tests plus TypeScript/lint/build, with all 49 inputs freshly hash-matched
by root. Root also records post-terminal 113-input/95-candidate/49-frontend checks
all matching. These are recorded root/author results, not tests rerun by this
reviewer, and do not cover a corrected I1 or the forthcoming X1/X2 reproductions.

This review used shell text reads/searches/hashes only and wrote only this report.
No imports, Python, tests, SQL, collection, network, browser, credentials, installs,
Git writes, or implementation edits were performed. Verification-before-completion
discipline keeps the source recommendation conditional on root's corrective gates
and final cross-group adjudication, notwithstanding the green frozen aggregate.
