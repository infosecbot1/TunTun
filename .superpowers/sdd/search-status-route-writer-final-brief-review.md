# Route writer final brief — independent source consistency review

2026-09-23. SOURCE ONLY. Reviewed the complete future implementation brief at
SHA-256 `86fc641b3bbe37d8102c521eb0de2a7e26ffa5285c61de81c54c97c7eafc5e71`.
**Findings: Critical 0 / Important 0 / Minor 0.** No additional material brief
correction is recommended. This verdict concerns the specified next increment;
it does not accept implementation, test execution, production composition or
the full objective, and does not release route work.

## Checks against adopted contracts and actual source

- **Sealed authority and continuation:** brief 57–80 and 129–138 preserve the
  adopted exact route APIs, canonical byte baseline, real same-task DECIDING
  owner, captured r/r+1, latest authentic resolved permit and post-read identity
  check. They forbid SQL-derived authority, replacement inputs, unsealed generic
  issuance, first-write adoption and replay repair. Current reservation precedent
  is `services/search/status_writes.py:494–576` and
  `services/search/operation_handoff.py:146–164,187–224`; these are not evidence
  that the proposed route APIs exist. Actual source still has the equal-source
  early return at `services/search/route_authorization.py:1505–1518` and the
  adapter still uses the unbound shell at `bootstrap/container.py:1703–1720`.
  Brief 84–99 requires the genuine source extraction and claim/insert/bind/CAS
  correction, rather than treating those existing gaps as working behavior.

- **Route-bound reserved refresh:** brief 101–107 correctly carries blueprint
  10.3's reserved-to-reserved relation into this increment. Blueprint 6 and 10.3
  require matching current/index revision and exact unchanged phase, validation
  and source pointers; the brief explicitly requires both CASes, real canonical
  route/accounting proof and actual candidate capture. Current repository
  `transition_in_uow` at `adapters/sqlcipher/search_status_repository.py:510–598`
  rejects route-bearing sources and updates only current. The named expansion
  is therefore necessary future work within the declared repository file, not
  a silent assertion that the current transition already works. The core draft's
  read-exit and supersession calls at 687–697 and 754–766 depend on it. Preserving
  reservation-only refresh and deferring first-pass/validation/receipt/closing
  transitions matches the bounded increment without waiving their later gates.

- **Both partial-entry shells:** brief 117–127,137–138 and185–188 explicitly
  require same-original/same-task recovery outside the successful-entry branch,
  preserve the primary error, condition exit on successful entry, and prohibit
  fabricated write acknowledgment/retry after entry or bind failure. Actual
  `adapters/sqlcipher/async_unit_of_work.py:266–355,426–460` can retain the native
  original and writer lock when entry's attempted cleanup fails; `aclose` is
  the existing recovery seam. The shell draft's two-path test at347–424 calls
  real synchronous entry, raises after BEGIN, fails connection close once and
  asserts recovery before caller delivery. This is a source-defined obligation
  and unexecuted case, not proof that the future wrappers satisfy it.

- **Coverage attribution:** brief43–48,181–191 and221–224 accurately keep core52
  and shell40 root-owned and UNEXECUTED, require removal of `__test__=False` only
  after release and distinguish prerequisites from genuine behavioral RED.
  The actual draft guards are core47/shell42. Shell487–546 brackets the actual
  `_WorkerFacet.claim` with the existing worker/loop barrier in both orders and
  inspects real original outcome, source writes and cursor before draining the
  existing cleanup owner. The brief no longer attributes those races or actual
  retirement proof to core52. Actual retirement/full lifecycle remain later
  mandatory integration work. This review checked those relevant draft seams;
  it did not collect cases or independently execute/recount the full matrices.

- **Timing, denial and abandonment:** brief149–159 preserves the resolved I1
  correction: one route timestamp after genuine acknowledged allowed reservation,
  unchanged 30-second expiry bytes on continuation, retained earlier policy
  snapshot and advancing-clock integration coverage. This is required by actual
  `services/search/receipts.py:368–369`; current policy still uses its pre-reserve
  timestamp at `mode_policy.py:147,192–202,248–249`. Brief161–177 correctly
  separates genuine denied results from malformed allowed pricing, and selects
  abandonment only from the exact still-active route permit's completed rollback.
  Current generic release at251–259 is explicitly future work. Actual
  `services/budget/guard.py:1455–1517` independently checks real allowed/reserved
  and unsent transport/call conditions before release. The repository's reserved
  state at1241–1247 requires allowed accounting, while route insertion's budget
  matcher at `route_authorization.py:711–730` requires reserved state. Thus the
  brief's authentic released-accounting projection and rejection of later INSERT
  are compatible. Preserving cancellation/primary exceptions and existing public
  workflow close at `workflow.py:810–820` introduces no public retry policy.

## Scope and newly reported composition failures

Brief24–25,31–40 and204–219 expressly limit this release to seven production
files and route-related changes, with workflow forwarding/port alignment and the
existing route adapter. They also require eventual one-process-bridge wiring to
the real handoff and all writers, real start/lifecycle/receipt integration,
inventory of remaining callers and separate reporting of their actual failures.
That is a bounded increment, not a conflicting claim of full workflow readiness.
The migration0022 kernel exception remains confined to the named predecessor
fixture at199–202; no post-barrier or optional production bypass is authorized.

Root supplied the new terminal-evidence artifact
`search-status-budget-writer-implementation-v2-deferred-handoff-failures.md`,
SHA-256 `31eadf126cbd782e786368d5b2df147b71d0fb06432654b287cc65092d0dd4b6`.
It reports 39 failures and410 passes in the separately owned budget run, with the
common `_OperationHandoff(status=...)` constructor failure at `workflow.py:795`.
I read that report and independently checked the actual constructor/call seam:
`operation_handoff.py:118–126` requires status; `workflow.py:795–798` omits it.
`container.py:2927–2931` also retains unaligned budget/route composition.
Forwarding `handoff`/`record` from `_decide` cannot resolve these constructor and
shared-wiring dependencies. The brief already acknowledges this at24–25 and
207–209, so the new evidence does not introduce a new brief finding. Its required
modified handoff gates cannot be reported green on the strength of other suites;
remaining workflow-facing failures must stay explicitly failed/deferred, with
mandatory full-objective resolution. No per-test bridge, optional constructor
default, excluded caller or historical green result can discharge that work.

## Evidence identity and review limits

Read the complete final brief, retry adjudication/preparation, prior review and
rereview, shell root review, source-writer interface report and root adjudication;
checked blueprint4/6/10 and the actual source seams above. Applied the review
skills' source-verification and severity rubric, plus evidence-before-completion
limits; using-superpowers explicitly exempts dispatched subagents. No children,
Python/SQL/imports/collection/statics/tests, Git, installs, network/listeners,
credentials/devices, cleanup, new worktree or production/test/draft edits. The
only write is this new report. Root retains sole runtime ownership. Concurrent
budget work is not accepted by these read-only source observations.

SHA-256 identities, paths relative to this worktree (`search/` means
`apps/core/src/tuntun_core/services/search/`):

```text
route retry adjudication       f13d216f6a2368e13d5dcc8822b81636a88873b267533a27ce0d945b4790f954
route retry preparation        96cae5189ff84f23fde77769722b37fbce30e9a6b4d2498f7f979084febe719b
prior brief review             07a13dac714800a29404d79370a27a429ecfcaf8f627c315b1eef03b1f3e941b
prior brief rereview           5ab82e919d6fe48f033d5fc46f82411b28f1bbd159c3593a647d2e6d313f4562
shell root review              c1bac03886e3b398dcfeb10b67b2780244674ae7ac57655b3ab271dba6a187d2
source-writer report           ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1
source-writer adjudication     89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b
repository blueprint           b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10
search/status_writes.py        ca842e989002067d24a0ee1e4da2571ed47d2ea2ad9ad06fbd40ef742bdc942e
search/operation_handoff.py    b08c0ee5f5460ba312f6f94a9683ee6d1a4d2f3429eb54d0c967702ce786b655
search/mode_policy.py          097c85d285e61d8479b4ff562b022ca4499dafb62536d2f2b1fb0e03ea5ef4c2
search/workflow.py             805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f
search/route_authorization.py  1168fa5bb17b0a49d98074677dfe14b683719a8ea078784ace7c9fbffe8a9526
search/consent_budget.py        36efc2bbed9f592d3cfc1c85f4ca288ecfc638aa5ee1b5d4a43177fe626d7d05
search/receipts.py              68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
services/budget/guard.py        382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1
search_status_repository.py     6ca60279717221493fa4a74edfb2bb8fde61da9313f4d5bc9b1d1466f6b02e7a
async_unit_of_work.py           8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700
bootstrap/container.py         56c8e7734da39b997206facc4995cdc8cc6b334a645aa8f293b731b54bf3e4f4
core route draft               2544a379d2dcd25e92e0dfd606cab606d168154bdba2aab4769b300878080a55
shell route draft              2975c09a41c19b10f6427576829682bfa4982029af5f261ef9d05fb195ebf8f6
```

Fresh before-images, explicit sole-runtime/file handoff, genuine RED/GREEN,
independent implementation review, exact final patch/hashes and root verification
remain mandatory before accepting the future route increment. All later objective
and standing hold requirements remain active.
