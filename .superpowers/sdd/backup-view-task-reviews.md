# Owner backup view task gates

## Task1 revision1: Needs fixes

Independent backup_view_tokens_review inspected incremental baseline diff. One
Important finding: open_cursor/open_handle leak AttributeError for uninitialized
exact OwnerRequestContext with missing slots, instead of the specified content-free
PermissionError. Sent to original implementer with focused RED/GREEN regression and
re-review required. Crypto separation/canonicalformat/contextbinding approved in
substance. Cross-task checks pending: existingprofilekey wiring and independent
currentauthorization in readers/routes. Root owns those acceptance checks.

Minor maintenance: disclosed inherited LangChain warning in Python test imports;
keep tracked and unsuppressed, no dependency maintenance in this slice.

## Other tasks

Task2 implementation finishing; corrected generator command requires --write,
followedby --check and actualTS markers. Original premature ready message was
corrected and independently checked by root. Keep existing public lifecycle enums;
six-state restriction belongs to SQL source emission, not a DTO compatibility break.
Task3 implementation complete, independent review pending. Task5 implementation
running with current generatedtypes. Tasks4/6 pending slots/dependencies.

## Task1 revision2: Approved

Independent re-review confirms the missing-slot repair: both opens now yield
generic PermissionError, with four focused regressioncases and unchangedcrypto
formats/authoritybinding. Spec Compliant / Quality Approved, no Critical/Important
findings. Inheritedwarning remains tracked nonblockingminor. Root244-test BatchA
includes all62newtoken+54profilecursor tests; v2 frozenhashes are recorded. Cross-task
keysource/currentauthorization checks remain Task4/6/finalreview. Task1 accepted;
do not redispatch.

## Task3 revision1: Needs fixes; revision2 ready

Independentreview approved narrow migration/packaging/roundtrip in substance;
Important missing SEARCH assertion could let fullindexscan pass queryplantests.
Originalimplementer strengthened both queries, recordedactualSEARCH plans and
focused2passingtests. Root independentlyreran2pass; v2diff/hashesready. Rereview
pending. Inheritedwarningtracked. No productionmigrationchange.

## Task5 revision1: Needs fixes

Independent UIreviewfound twoImportant issues: same-facade concrete session changes
had no observable controllerinvalidation; clientvalidation improperly applied
SQL-only noexpiry/noemptybands rules to compatible publicDTOs. Minor: handlemin16
missing. Originalimplementer receivedallfindings inonefixwave with requiredRED/GREEN
andpubliccontractparity plus observableephemeral sessioninvalidation. No new
persistentauthority/authgrant ormajor-designchange. Root139JS/typecheckpass onv1
doesnotclose thesefindings. Revisedreport/diff/rereview pending.

## Task2: Approved

Independent APIreview Spec Compliant / Quality Approved; noCritical/Important
findings. Cursor-onlycontract, exactresult/rowtypes, postawaitauthority, required
NULLcoherence, summary/detail separation and generatedcontract parity verified.
Root163BatchBpasses withfrozen12filehashes. Cross-task checks assigned to4/6:
fixed100source, actualpersistedstates/creatingNULL andtwoargumentproductionbinding.
Inheritedwarningtrackednonblocking. Task2accepted; do not redispatch.

## Task3 revision2: Approved

Independent rereview confirms both first-page and cursor-page EXPLAIN tests now
require SEARCH with the exact composite index. Spec Compliant / Quality Approved;
no blocking findings. Root reran both cases successfully after the test-only fix.
Migration and packaging remain unchanged from the 244-test BatchA. Task3 accepted.

## Task4: Approved at task gate

Independent source review: Spec Compliant / Quality Approved, no Critical or
Important findings. Exact nine-column household projection, validation including
sentinel, primitive worker return, same-UoW authority, rollback and truthful writer
states verified. Root BatchC covers 38 source cases plus neighboring metadata and
offline PTT. Minor: explicit source-test rollback-event assertions could be broader;
Task6 runtime adds real rollback events for this same reader. Final review must
triage that coverage note and inherited LangChain warning. Cross-task token/DTO/
index/bootstrap/route checks remain root integration responsibility.

## Task5 revision2: Approved at task gate

Independent rereview confirms all prior findings resolved: observable same-facade
session invalidation without App rerender, late success/error suppression, full
public DTO band/expiry domain and handle minimum. Spec Compliant / Quality Approved;
no remaining findings. Reviewed RED then 142 JS/TypeScript/ESLint GREEN report.
Root independently confirms TypeScript and 142 JS tests, plus warning-free ESLint.
SQL emission, generated drift and production wiring remain integration checks.
Existing visual design preserved.

## Task6 revision2: Approved at task gate

Independent composition review: Spec Compliant / Quality Approved, no Critical
or Important findings. Exact dependency identity, new filter signature, direct
and ASGI/DPoP traversal of 101 writer-backed IDs/states, same-UoW current authority,
rollback observations, archive trap, stale credential/session and post-await
HTTP denial are covered. Root BatchD independently passes all 13 owned tests and
105 neighboring profile/passkey cases. Minor: runtime dictionary comparisons lose
the returned order, though they prove UUID uniqueness/completeness/state; final
review should triage this alongside source ordering tests. Inherited LangChain
warning tracked. Exact SQL/token/DTO/mutation compatibility and worker bounds are
cross-task final checks, not claims inferred solely from the binding diff.

## Integrated review: acceptance held for cross-request invalidation

The final reviewer confirmed an Important session-observation gap: low-level
TuntunClient clears authentication for transport/nonce failures, but only explicit
facade actions and backup-request catch publish the new revision. A concurrent
non-backup request (including status stream retries) can therefore leave a mounted
backup page/dialog stale. Root inspected the same clear/send and facade forwarding
paths and confirmed the missing notification boundary. Full final findings are
pending; one complete TDD fix wave will follow, with fresh hashes/tests/rereview.
Current final-v1 source hashes/tests are baseline evidence, not final acceptance.

Final integrated review v1 verdict: Needs fixes, one Important and no Critical.
The Important is exactly the non-backup invalidation gap above. Both original
coverage notes are confirmed nonblocking: rejection rollback is correct by UoW
exit/terminate inspection; source monotonic-order validation and order-preserving
projection are correct, but sequence assertions could better prevent regressions.
One fix wave sent to original UI implementer with real-facade non-backup RED/GREEN,
old-client identity guard, single revision per transition, and optional targeted
Python coverage improvements in the two existing reader/runtime tests. No Python
production changes authorized by this wave. All review findings sent together.

Final reviewer named unchanged-code checks: low-level invalidation, UoW cleanup,
production authority, worker transport, writer/manifest format, query/revalidation
helpers, profile key separation and detail restrictions. No further product issue
found. Rereview will inspect refreshed exact incremental package and test report.

Final-fix RED confirmed by implementer using real facade plus injected low-level
transport, not a fake session observer. A non-backup overview failure cleared
authentication while page2/history/restore dialog remained; low-level observer
received zero calls. Focused App/client selection:2 expected failures,110 skipped
by -t selection. Central identity-guarded observer implementation underway; no
blocker. These selected RED skips are not final regression skip counts.

## Final integrated rereview: Approved

Final reviewer inspected the seven-file fix wave and complete report. Verdict:
Approved for this offline slice, no remaining Critical/Important/Minor findings.
Central concrete-client invalidation, identity guard, exact-once revision and
observer-error isolation resolve the Important. Real-facade non-backup failure
test proves page/history/dialog cleanup without App rerender. Rejection rollback
events and ordered decoded source/direct/HTTP IDs close both coverage Minors.
The other35 source files match the previous review. Root caught and mechanically
formatted two test-only list comprehensions; reviewer explicitly confirms those
formatting-only changes do not alter approval. Final source package is final-v3;
Task6-v4 supersedes Task6-v3 solely for formatting.

Inherited LangChain warning and unused LocalAuthentication mypy override note
remain disclosed environment diagnostics, not regressions hidden or suppressed.
All cross-task items are closed by root evidence and final integrated inspection.
No installed/hardware/full-project readiness or actual merge/release is claimed.
