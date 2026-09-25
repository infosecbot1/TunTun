# Global privacy reconciliation — whole-increment review v1

2026-09-21. **Spec compliance: Approved for the bounded source/offline increment.
Quality: Approved with nonblocking Minor observations.** No Critical or Important
finding remains. Fresh connected evidence and final runtime rereview have been
consumed. This verdict does not accept full Phase 1, installed/home readiness,
durable global audit, or historical cancellation availability.

## Review identity and scope

- Base/HEAD supplied by root: `f779ee813929fdcf142d4adc681d2704c83f3a09`.
  Existing files were reviewed against exact preserved pre-increment copies,
  not against unrelated dirty changes. No commits are part of this increment.
- Read the complete selected design, implementation plan, requesting-code-review
  reviewer template, preconnected evidence, Task6 root progress, component1–5
  root verification, SQL/timeout v2 reviews and implementation reports, and final
  runtime report. Reports are evidence claims, not substitutes for source.
- Read all 8,046 lines of `global-privacy-final-frozen-source-v1.diff` once in
  consecutive chunks. Independently matched packet SHA-256
  `d9680dffd5c418ad71382a1b7104253b94fac8cb47391147952236bf7214c789`, its22
  embedded current-file hashes, SQL source `971600b79ca93b84ebe9303d1d8bca6acd7687fb1bd3e056e267c328068fc513`,
  and timeout source `82fa2e52d2c044d9bad30b84534eb741d4810454a2335747887cdd9a41671ada`.
- Subsequently read all1,015 lines of the25th-file runtime v2 packet. Matched
  packet `c6e075780690117959a2b24df2f8456b987f6dd7598db2772d7074907524527f`,
  runtime source `0c8f917d998dccf22995aa9fd69cb953155d3a464381e621e8780133267d28f7`,
  and report `c12c7d499b411ba44270dc36f22aeff60d202656e4b01dd0bfeb6e62509b078e`.
- Final continuation read `global-privacy-root-final-v1.md` and the runtime v2
  rereview completely, without repeating source review. Independently parsed the
  connected/producer XML, matched their exact hashes, matched all27 final source/
  spec/plan hashes, checked the432-path baseline and all15 preserved before-copies.
- Bounded outside-packet checks examined native comparison/health/affinity/caller
  seams, real BEGIN IMMEDIATE/SQL cancellation/commit ownership, Guard's existing
  settlement and actual-row-month freeze paths, production owner construction and
  retention, Qwen/search tracker wiring, duration defaults, and removed build
  override callers. No unrelated source review or duplicate suite was performed.

Shortened production source references below are relative to
`apps/core/src/tuntun_core/`; test and artifact references are repository-relative.

## Strengths

- `services/privacy/reconciliation_boundary.py:137` and `:182` bind exact Core,
  authority, tracker, manager/coordinator, Guard, provider-call repository and UoW
  identities. Issuance is lazy-loop-bound and does not demand healthy/empty/CLOSED
  job state; consumption checks health, exact epoch/raw word and the absolute
  loop deadline. Copy seals and the separate SQL-native method preserve the
  distinction between an on-loop proof and a thread-safe observation check.
- `services/privacy/transport_reconciliation.py:116`, `services/sessions/manager.py:104`
  and `services/sessions/turn_coordinator.py:342` join concrete cancellation,
  independently drain producers, and inspect retained physical owners using
  base Future.done. Logical IDLE or no active turn alone cannot earn transport
  success. Budget progress does not await robot acknowledgements.
- `services/budget/reconciler.py:210` rechecks the full proof after actual UoW
  acquisition. Every reservation snapshot/page/final-absence callback performs
  its own native check under the existing writer transaction. Canonical bounded
  mapping validation precedes whole-page dispatch; finite keyset progress and
  the final unfiltered absence query cover the entire composed database.
  Existing Guard evidence, conservative settlement, ledger insertion and
  rollback-before-actual-month quarantine behavior remain the accounting owner.
- `workers/privacy_post_response_worker.py:770` preflights the original caller
  before cache/task indirection. Its four adapter calls share one attempt scope
  and loop deadline, with independent audit/component factories. Durable job
  identity survives new closure generations; a marker is a historical fact.
  Final global cache identity/currentness checks and credit are synchronous.
- `bootstrap/container.py:2557` constructs the boundary after its existing
  manager/coordinator and reuses the existing Guard/reconciler/factory. Disabled
  construction returns before boundary creation. The removed injection names
  have only two intentional negative signature assertions across apps/tests/
  packages/scripts. Fixture migrations retain required scope keywords and
  scope-free audit behavior without claiming worker doubles are native proofs.
- Connected source witnesses use real SQL transactions, retained producer and
  effect handles, real durable job/audit replay, exact retry identity, and
  physical-orphan denial. Runtime correction explicitly joins search handoff
  cleanup before its dependent budget proof; SQL correction observes proof
  completion separately from SQL-entry blocking and requires the retained
  cancelled effect to raise cancellation rather than return a late receipt.

## Issues and carry-forward dispositions

### Critical

None identified in the reviewed source increment.

### Important

None identified in the reviewed source increment. Required fresh connected
verification is now available and reviewed; approval is bounded as stated above.

### Minor

1. **Retained Task3 M2 — protect test acquisition cleanup.**
   `tests/integration/budget/test_privacy_all_open_reconciliation.py:458` obtains
   proof, and `:473` installs the observer/acquires the blocker before its `try`
   at `:484`. A setup failure can bypass native cleanup or observer removal.
   Extend the cleanup guard around acquisition. Exercised body/timeout paths
   have cleanup; this remains nonblocking test resilience debt, not an observed
   runtime leak. Task6's improved cleanup does not erase this separate finding.
2. **Retained Task5 precision suggestion.**
   `tests/integration/identity/test_production_container_wiring.py:698` captures
   SQL during setup as well as the worker call. Clear capture immediately before
   the call and explicitly record final transaction completion for a tighter
   zero-row regression. Concrete worker return and snapshot/final SELECTs are
   present, and Task6 separately covers late commit behavior; no production fault
   is demonstrated.
3. **Retained verification qualifications.**
   `.superpowers/sdd/global-privacy-task-1-report.md:1` initial missing-module RED
   was a collection failure; later owner/Guard regression RED/GREEN does not
   retroactively repair that chronology. Preserve it without manufacturing RED.
   `.superpowers/sdd/global-privacy-task-2-report.md:92` exploratory imported-test
   mypy errors are distinct from the required strict production checks.
   LangGraph/LangChain pending deprecation and unused LocalAuthentication mypy
   configuration remain disclosed. The provider_routes assertion-rewrite warning
   has no established baseline provenance and must not be called inherited.
   None calls for dependency/configuration changes within this increment.

Task4 I1/I2 cleanup/shared-fixture findings are closed in reviewed source; its
finite-deadline fixture-report overclaim is corrected to expiry checking per
root's report. Worker fixtures do not reject every nonfinite deadline and do not
claim production proof coverage. SQL v1 I1–I3 and timeout v1 I1 are closed by the
reviewed causal assertions/error-preserving cleanup. Final runtime v1 I1/I2 and
the concurrent-loser oracle are corrected in the reviewed v2 source; the separate
runtime rereview independently approves those corrections with no remaining
Critical/Important finding. Its warning Minor is retained in item3 above.

## Cross-task verification disposition

Source review resolves the earlier component-only cannot-verify items for exact
composition, disabled mode, caller/clock/shape enforcement, whole-DB selection,
inside-lock native ordering, retained ownership, cache identity, fixture/caller
migration, and worker independence. The selected120/15/1/2-second defaults remain.
Guard authentication internals and all unchanged migration/restart behavior are
consumed dependencies; this review confirms delegation and selected integration
witnesses, not a new full audit of those subsystems. SQLCipher BEGIN IMMEDIATE and
actual cancellation/commit joins were directly checked at their owner seams.

The runtime source covers exact Core Qwen pre-reservation ownership, real
controlled-search reserve/pending handoff and PTT retained-close descendants.
The SQL source covers actual AttemptRunner reserve-commit cancellation, native
changes before acquisition/during commit/between pages, late worker commit,
terminalizer uniqueness and unfiltered absence. ProductionContainer uses the
same concrete owners; its construction/zero-row witness complements NativeCase
tests. Root's fresh12-module connected gate now exercises these together; all9
runtime,6SQL and2timeout cases are present in the independently parsed XML.

Global witness audit is explicitly synthetic and scope-free; job/audit replay is
real and durable. No durable-global-audit API, arbitrary-process writer coverage,
household provenance absent from schema, installed/home deployment, hardware,
provider traffic, credentials, or commissioning is certified.

## Historical timing qualification

The timeout success variant requires actual default1.0-second timeout while SQL
and cleanup remain owned, fenced admission/results/accounting, then two successful
forwarded closes, citation revocation, terminal exact owners, lock release and
factory shutdown. The sensitivity variant proves a second-close error cannot be
counted as a success. Both final variants passed in the fresh connected gate.
I accept root's proposed qualification as satisfying the plan's explain-or-bound
requirement for this specific injected finite delayed-SQL safety branch. This is
bounded offline safety containment, with the availability limitations below.

The original natural search timeout remains historical HOLD: no original
per-await trace or cause, frequency estimate, worst-case latency, reliable
one-second completion, permanent-stall termination or owner recovery is proven.
Safety-blocked admission remains after cleanup by design in this witness. No
retrospective passing count or full Phase1 acceptance follows.

## Fresh evidence and preservation

No suites were rerun by this reviewer. Root executed the gates; this review
independently checked the resulting XML and frozen artifacts. Counts overlap
and must not be summed as project-wide coverage or completion percentages.

- Connected root session77242, terminal chunkc742de, exit0:261passed,
  1 inherited warning,114.29s reported wall duration. Parsed XML independently:
  261cases,0failures,0errors,0skips,12modules (not the earlier coordination typo13).
  `global-privacy-connected-gate-v1.xml` SHA-256 matches
  `72f270aa8aab8f702acc133e6f2fb12d4ff40221b5825d96718d458ff80ed8df`.
- Exact connected selections: boundary8, transport16, all-open accounting18,
  worker70, runtime9, SQL lifetime6, timeout2, audit replay4, identity wiring44,
  provider wiring42, e2e interrupt12, fault scenario30. The command is fully
  recorded in `global-privacy-root-final-v1.md`; all final Task6 partitions are
  represented. Root reports no pending-task, unraisable or teardown failure.
- Required producer gate:226cases,0failures,0errors,0skips independently parsed.
  `global-privacy-producer-regressions-v1.xml` SHA-256 matches
  `953b4e744975115abd8ed9df1e09650a33db2f3929056f94a0e87daf6a9782c9`.
  The10-module command and root21021terminal exit0/16.06s/1warning are in
  `global-privacy-root-preconnected-evidence.md`. Its natural timeout-case pass
  does not identify the cause of the historical miss; no original trace exists.
- Root reports terminal1d3ec6 clean Ruff check/format for all25 changed Python
  files and full diff check; strict9-production-module mypy reports no issues
  in terminal8417/42374d, with the existing unused configuration note. These
  statics were not duplicated by the reviewer.
- Final manifest `global-privacy-final-source-v1.sha256` hash matches
  `51df5e0231b6cf274ccd7483734421e145346be2bb990e3ee01f57d35f723cb1`;
  all27 entries independently match current bytes. The25 reviewed Python paths
  and selected spec/plan are thus unchanged after the connected gate.
- Baseline manifest hash independently matches
  `867a4c173ba3f4eae42e477d085bfbc4828ccb70c6d122b221f339469e7d9c52`.
  Its checksum run yields425unchanged paths and exactly7 intended mismatches:
  container, manager, coordinator, identity/provider wiring, audit replay, and
  formal plan. All15before-copies independently match:6baseline hashes and9HEAD
  blobs. The expected seven mismatches are preserved authorized edits, not an
  unexplained verification failure.
- Root's expanded inventory is451=432prior+19assigned paths, with no missing or
  out-of-scope addition; HEAD unchanged and index empty are root's final audited
  facts. This reviewer directly verified baseline/before-copy preservation and
  final content hashes, and did not rerun the broad inventory or alter Git state.

Component-only cannot-verify items that concern this increment are now resolved
by the reviewed composition/source and connected/producer evidence. Retained
limits concern explicitly untested domains: durable global audit, arbitrary
process writers, installed/home/external systems, unchanged subsystems beyond
the selected controls, and historical availability. They are not silently
converted into additional feature coverage. TDD chronology and all Minor
findings retain the dispositions above.

## Assessment

**Spec verdict: Approved for actual global privacy reconciliation within the
selected source/offline scope. Quality verdict: Approved with the retained
nonblocking Minor observations. Ready for root's bounded increment acceptance:
Yes.** Exact observation and owner provenance persist across worker, concrete
transport, producer drain and whole-DB accounting, with connected evidence for
stale-credit denial, retained SQL lifetime, durable marker retry and physical
cleanup. No production fix is required by this review; the two test-resilience/
precision suggestions may remain tracked without broadening this increment.

The historical natural timeout/availability HOLD remains, and fullPhase1/home/
release acceptance is not granted. No merge or Git operation is authorized by
this review. All reviewer commands are terminal; no reviewer test/process/session
handle is live. Root/partition terminal statuses are reported in their final
artifacts, not inferred through process discovery. Sole write is this report via
apply_patch; no source, test, Git, dependency, external-system or process-control
mutation was performed.
