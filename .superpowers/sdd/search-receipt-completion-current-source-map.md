# Receipt-backed completion: current-source diagnostic map

2026-09-24. Independent source/report work while ROOT qualifies UNKNOWN controls.
Only this report was written. No implementation, imports, runtime, tests,
collection, lint/format, Git writes, installation, network or installed/native
system action. This is **not an implementation plan or source/runtime release**.
Line references describe the source identities at the end; ROOT's concurrent
qualification result is not assessed here.

## Finding and bounded direction

The previously accepted receipt-backed completion contract remains only partly
implemented. The smallest coherent production direction still joins four edges:
receipt-preserving live close, actual successful finish followed by durable
completion, normal answer awaiting that completion, and same-household next
admission replacing only a genuinely completed predecessor. Ordinary-close2 is
the first existing diagnostic target, not sufficient acceptance by itself.

Three significant changes invalidate a literal replay of the older map:

1. Mandatory handoff factory/repository construction and production graph identity
   already exist. Do not recreate the old constructor migration wave.
2. Durable subject/process binding and genuine owned route-cleanup capture now
   exist. Completion and replacement must preserve these accepted requirements.
3. Accepted direct-answer test bodies and their separate child validator explicitly
   assert an unfinished, nonretired completion token. A successful implementation
   must intentionally replace those staging assertions with real positive SQL
   completion, while retaining each unrelated failure scenario's exact contract.

An additional proof limit needs ROOT assessment before release: the persisted
receipt verifier checks canonical receipt/accounting bindings but does not
authenticate the entire stored receipt with a trusted signing/verifying input.
The accepted live-owner receipt producer is stronger than that persisted read.
This report neither declares existing live-owner work wholly blocked by the
unanswered audit decisions nor silently treats the read verifier as complete
persisted authentication.

## Settled contract versus decisions for ROOT

The old map, `search-status-receipt-completion-next-source-map.md`, was read in
full. Relevant normative sections were checked directly against:

- `search-status-task3-repository-blueprint.md:344–401,549–588,962–1051`: exact
  producer-owned completion, terminal receipt-preserving close, two-copy revision
  CAS, current-summary replacement only after completion, source retention and
  watermark continuity.
- `search-status-private-bridge-execution-contract.md:355–481`: bounded six causes
  and two physical scopes, claim-time generation fencing, post-claim preservation,
  actual finish once, weak finishing-task identity and distinct post-finish errors.
- `search-status-private-bridge-contract-adjudication.md` and
  `search-status-private-bridge-contract-acceptance.md`: accepted I1/I2/M1
  corrections, explicitly source-contract acceptance, not production acceptance.

Already settled: both receipt outcomes; actual native original ownership through
commit/full exit/ack; receipt/route/accounting preservation; no successful
completion from failed resource cleanup; no new finishing task/lease; exact
same-token rollback retry by its living finishing task; unknown/incomplete stays
fenced; current A cannot be replaced before real completion; no new audit source.

Still requires ROOT's bounded design assessment (not repeated user questions):

- Where the private lexical close/completion shells live and how workflow calls
  them while preserving the exact same finishing task. A handoff-private shared
  implementation is plausible; no generic callback broker is established here.
- How the producer handles an invalidated pre-claim cleanup permit versus a new
  post-claim cause, and whether any bounded automatic retry is part of the slice.
  Existing same-token rollback capability is not an automatic retry policy.
- How post-finish failure is surfaced without entering `failed` with no lease,
  losing the primary exception or claiming completion/replacement.
- The precise live-receipt proof available after the producer's sealed input is
  released, and whether the accepted same-process lineage is sufficient for
  this bounded scope or needs an additional already-authorized verifier seam.
  Any new persisted authentication/key/version/legacy policy is outside this
  diagnostic authority. Do not infer approval from generic delegation.
- Exact staging-test migration and regression partition after semantics change.
  Historical accepted counts cannot be treated as an unchanged oracle for the
  three success scenarios whose specified pending behavior is being repaired.

No_web/failure/interruption/audit-backed terminalization, restart ownership,
historical direct-close adoption, lifecycle parking and owner-audit lineage remain
outside this receipt-only direction. No new major decision is selected here.

## Current native seams

In this section `search/` means
`apps/core/src/tuntun_core/services/search/`; `sql/` means
`apps/core/src/tuntun_core/adapters/sqlcipher/`; `services/privacy/` means
`apps/core/src/tuntun_core/services/privacy/`.

| Seam | Current exact source | Existing behavior and remaining gap |
| --- | --- | --- |
| Handoff dependencies | `search/operation_handoff.py:190–209` | Required `status`, `uow_factory`, `status_repository` already retained. `_HandoffStatusWriter` at80 has close transition and route-removal methods, but no completion writer. |
| Cleanup issuance | `search/operation_handoff.py:333–353` | Actual record/cleanup owner or native fallback driver required. `_status_cleanup_mutation` delegates existing sealed generation/source issuance. |
| Original binding/ack/retry | `search/operation_handoff.py:442–495` | Finish uses weak actual task identity; cleanup uses actual cleanup owner. Waiting drains earlier original before another mutation UoW. Reuse these exact owner checks. |
| Begin/replacement fence | `search/operation_handoff.py:507–534` | Previous binding, live lease or unretired slot blocks begin. New subject context must flow into bridge admission. Retirement is necessary but SQL replacement is still missing. |
| Real finish | `search/operation_handoff.py:578–605`; `services/privacy/operation_lifetime.py:92–107` | Checks readiness/scopes, invokes actual `finish_body`, seals/returns completion permit, then clears lease/plan/quiescence/cleanup. No durable completion write here. |
| Post-finish failure | `search/operation_handoff.py:608–620` | `failed` requests cleanup and asserts lease/quiescence remain. It is unsuitable after actual finish; never recreate a lease to use it. |
| Late/direct close | `search/operation_handoff.py:622–654` | No-lease or unrelated close uses invocation-local direct resource handling. It cannot acquire another task's pending finish token or mutate replacement B. |
| Immediate cause fence | `search/operation_handoff.py:677–711` | `_request` records causes/scopes synchronously through bridge `_close`, preserves one cleanup owner/fallback, and tracks distinct causes even in one physical scope. |
| Live cleanup driver | `search/operation_handoff.py:778–843` | Drains prior status original, quiesces producer, resumes lease, applies resource scopes. No receipt-preserving close transaction. Finally calls finish; None faults coverage/pending recovery, non-None is not persisted/acknowledged. |
| Normal answer | `search/workflow.py:1357–1365` | Successful `_answer` calls finish then returns, discarding completion. Catch-all currently calls `failed`; add no after-finish use of that branch. NO_WEB at986 is a separate held terminal-source case. |
| Existing lexical shell pattern | `search/workflow.py:993–1061` and1063–1129 | Same native original factory/entry/bind/run_sync/commit/exit/aclose/ack with primary preservation. Useful source pattern, not proof new close/completion paths inherit it automatically. |

### Bridge mechanics already available

`search/status_writes.py:768–803` validates cleanup events and exact sources.
`_candidate:906–971` preserves terminal phase/source/validation through close and
permits cleanup=true only for mark_cleanup_complete. `_cleanup_mutation:1533–1552`
and `_mutation_value:1554–1583` mint one attempt from exact cursor and causes.
`_bind:1585–1607` retains exact original/transaction ID; `_worker:1608–1656` checks
generation and selected cleanup event at claim, then retains candidate once.

`_ack:1658–1744` advances only a claimed candidate with original committed outcome
and complete exit; cleanup advances acknowledged generation; committed finish
retires and clears weak witness/sealed state. `_retry:1746–1770` permits affirmative
rollback retry at the same cursor, including finish after closing. `_close:1772–1791`
fences unclaimed work without revoking already claimed transactions.

`_finish_owner:1841–1853`, `_prepare_finish:1855–1882`, `_released:1884–1908`
already enforce the weak task identity, current cause acknowledgment, no unresolved
original, terminal source and cleanup=false, then seal one finish permit. These
are foundation to preserve, not permission to weaken guards to make close green.
Production bridge edits are not inherently required just because repository and
producer integration are missing; any necessity needs its own demonstrated gap.

### Repository and durable subject requirements

`sql/search_status_repository.py` currently has these boundaries:

- `start_in_uow:378–522`: claims genuine start, validates process/subject at410–428,
  proves any existing current then unconditionally rejects it at431–436. Checks
  operation UUID collision across current/index/**subject sidecar**; validates
  retained index and watermark; inserts genuine subject sidecar at477–483; final
  pointer CAS at507–519 accepts only a previously NULL pointer. Thus same-household
  A-to-B is still absent, and cannot be fixed by retiring only the in-memory slot.
- `transition_in_uow:808–965`: only four active-body events; rejects close_requested
  and finish variants. Existing two-copy CAS and source proof patterns remain
  applicable but do not authorize generic terminal refresh.
- `bind_receipt_in_uow:967–1098`: real source binding advances to answered/rejected,
  validation=true, NULL SQL context session, cleanup=false. There is **no**
  `mark_cleanup_complete_in_uow` method.
- `verify_bound_receipt_in_uow:1100–1144` intentionally requires cleanup=0. It
  cannot simply be reused as a post-completion verifier. Exact completed-source
  verification must preserve the new expected revision/state rather than relax
  the existing receipt-record replay contract globally.
- `_household:1512–1560` checks pointer/current identity, authenticated sidecar and
  current/index equality. `_receipt:1662–1695`, `_prove:1697–1776`, `_state:1778–1836`
  validate canonical route, subject, finance, receipt, ordering and terminal shape.
  The close/completion writer must reopen these facts in its original transaction.

`sql/search_subject_bindings.py:67–162` supplies actual per-operation MAC-backed
subject evidence, inserts once and validates retained operation/household/sequence/
turn/admission/epoch bindings. Replacement must retain A's subject evidence needed
by A's surviving route/index, use genuine B capture for B's new sidecar, and retain
all current sidecar UUID/sequence checks. Deleting/resetting evidence to admit B
would violate the newer source contract. No sidecar schema rewrite is indicated.

The accepted completion change is receipt-preserving close CAS then completion
CAS, with both current/index revisions advanced once per genuine write and only
current.cleanup_complete set. SQL terminal session stays NULL even though the
permit retains the original admission's context-session identity. B replacement
must prove A's terminal source/cleanup=true, replace only A current summary under
the observed pointer/watermark CAS, preserve A index/route/receipt/accounting/
subject sidecar, and allocate sequence+1. Expected uncontended revisions remain
receipt6 -> completion7, or receipt6 -> close7 -> completion8; additional genuine
causes can add close revisions, so those numbers are not universal oracles.

### Receipt authentication limit

`search/receipts.py:171–243` reopens settled succeeded accounting, parses canonical
SearchReceipt, and verifies its deterministic IDs, route/request/provider/review,
cost/time/count/outcome bindings. `parse_persisted_search_receipt:1447–1463` is
canonical model parsing. This read path receives no commitment root/key provider
and does not recompute the persisted result/source-set commitments. In contrast,
the genuine writer `_rebuild_in_uow:1037–1057` rebuilds from sealed draft/actual
settlement under its configured root and checks canonical equality, and record
at1059 onward uses actual owned receipt issuance.

Accordingly, calling the returned type `VerifiedSearchReceipt` is not evidence of
whole persisted receipt authentication. Existing producer-owned exact acknowledged
lineage remains relevant for live close, but the completion permit's source IDs
alone do not add a persisted cryptographic proof. ROOT should settle the narrow
proof boundary before releasing writers and label any intermediate acceptance
accurately. This does not authorize the held audit/store identity/version-retention/
legacy-adoption design or require repeating its unanswered questions.

### Resource cleanup and composition changed since the old map

`search/route_authorization.py:607–706` now implements real owned preparation,
native capture, seal, conditional mutation or rollback, exit and acknowledgment
through handoff's same factory/repository. Repository capture at2210–2285 proves
actual current/index/subject/receipt/accounting; settled receipt-backed routes
take preserved classification, not a fabricated removal or successful terminal.
The accepted settled-route retention is already implemented. Preserve exact
owned empty/preserved checks; do not bypass them with the old recording lifecycle.
`_direct_owned:656–672` also performs real citation cleanup; successful route
inspection alone is not all resource scopes or cause acknowledgment.

`apps/core/src/tuntun_core/bootstrap/container.py:2822–2834` already constructs
the process-bound bridge and same repository. At3403–3415 it constructs the
genuine subject authority;3416–3516 composes workflow, real route lifecycle,
receipt store and same factory/status/repository;3516 configures that source.
`search/workflow.py:923–933` forwards the same dependencies to handoff.
`tests/integration/search/test_search_status_graph.py:157–164,543–552,609–620`
already checks these identities and missing required arguments. Any extra trusted
verifier input would require intentional composition changes; none is assumed.

## Existing tests: coverage to preserve and gaps to fill

All paths below are current source observations, not collected/passing results.
Bare `test_*.py` names in the matrix mean `tests/integration/search/`.
The existing ordinary-close RED remains the exact two selectors in
`tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[answered_with_citations]`
and the same function `[no_accepted_public_sources]` (line458). Actual close at530
raises pending recovery; original finally source/accounting assertions stay intact.
Recorded evidence: `search-answer-receipt-positive-close-terminal.json`,
SHA8b7f80f9, 2 FAIL +2 teardown ERROR; no fresh run was made here.

| Required eventual test family | Current source foothold | What is still required |
| --- | --- | --- |
| Normal answer, both outcomes | `test_search_status_answer_path.py:260–343`, branches answer/no_sources/bad_citation | Real completion before return, both SQL copies/state, retired/cleared weak owner; keep all three receipt branches and no extra provider/receipt/settlement. |
| Ordinary live close, both outcomes | `test_search_receipts.py:458–552` | Real receipt-preserving close and successful completion; original receipt/accounting/route/retired-owner assertions remain positive. |
| Real finish identity/rollback/dead owner | `test_search_status_bridge_transactions.py:906,1725,1792` | Existing tests qualify bridge mechanics; add actual repository completion CAS/outcome, same actual owner retry, no repeated finish. |
| New cause before/after claim, scopes | same bridge module1555,1829,1940; answer shells248/439 | Real close SQL generation acknowledgment, claimed receipt drains before transfer, duplicate causes, same narrow error->cancel, added wide scope, no private result delivery after close. |
| Completion native transaction faults | `test_search_status_answer_shells.py:498,556,596,638,701,733,791,863` | Its current `_WRITES` is first_pass/validation/receipt, not close/completion. Add genuine targeted close/completion originals with rollback, unknown/incomplete, both CAS faults, commit loss, partial entry, cancellation, exit/aclose/ack primary preservation. |
| Same household A -> B | `test_two_pass_search.py:297–319,414,553` | Async real completion followed by same graph/household admission, genuine B subject capture and SQL replacement; B denied before A exit/ack; retain A source/sidecar/index and monotonic sequence. |
| Proof corruption and no repair | repository current proof + `test_search_status_receipt_integrity.py:195`; durable-subject projection tests136/194/246/298 | Each close/completion/replacement rejects stale tuple, missing/tampered source or sidecar, wrong owner/token, backwards time, pointer/current/index disagreement, already-complete/nonreceipt variant; assert no mutation/repair. |
| Composition/native end state | graph module157–164; `_observed_answer_fixture`; real sessions/tracker | Same factory/bridge/repository, custody before every new native entry, actual terminal tasks and session/tracker release, preserved genuine negative paths. |

Bridge `_receipt_apply_candidate` at247–264 explicitly mutates a **probe cursor**,
not durable cleanup SQL. `_open_replacement:228–244` uses a new random household.
Thus its accepted finish/turnover cases cannot satisfy the same-household writer
and retained-source acceptance requirement.

### Intentional staging-test migration, not blanket relaxation

`test_search_status_answer_path.py:321–326` currently requires terminal receipt but
cleanup=false and a pending finish permit. Its parent executes a fixed child in
`tests/fixtures/search_answer_direct_capture_probe.py`.
That separate validator `_check_common:200–252` requires `not slot.retired`, while
`_check_success:333–375` and `_check_pending_finish:378–389` demand the exact
unbound pending token for answer/no_sources/bad_citation. Those are explicit
current staging contracts, not positive durable completion evidence.

Any implementation scope must own both caller bodies and separate validator for
these three success scenarios, replacing only now-obsolete pending assertions
with actual completion/retirement/source/native-lifetime proof. Shared checks must
retain their original strict contract for dispatch/validation/validation_close/
rejected_close/factory_plan/unregistered and all other accepted cases. Do not
change a global not-retired assertion to optional and accidentally weaken faults.
Keep branch IDs/default unprepared behavior and the full original body meaning.

`tests/fixtures/search_answer_path.py:449–525` already has genuine captured existing
adult/source/session support. `_answer_workflow:393–412` intentionally installs
`_NoResources`; live-close tests must install the real lifecycle on the SAME graph
as ordinary receipts do. `search_answer_capture_observation.py:71–143` already
captures same-factory originals before entry and actual cleanup owners. New
close/completion originals must appear exactly once; do not duplicate observers.
No blanket change to the accepted shared capture lifetime or borrowed guard is
justified by this map.

## Smallest coherent scope to assess for implementation

The likely mandatory production owners are just
`services/search/operation_handoff.py`, `services/search/workflow.py`, and
`adapters/sqlcipher/search_status_repository.py`: add receipt-only close/completion
writer integration, normal/live-close awaits and exact positive predecessor
replacement. Their writer protocols need the completion member. Existing bridge,
route lifecycle, subject sidecar and graph wiring should remain foundations unless
a concrete current-source gap justifies a separate change. A required new receipt
authentication seam would add `receipts.py` and its composition dependencies only
after ROOT resolves the proof boundary above.

The direct regression surface necessarily includes ordinary receipts, genuine
answer bodies plus their separate validator, actual completion/cause/fault tests,
same-household reuse and graph proof. Existing bridge-probe tests should continue
to be labeled mechanics evidence rather than rewritten to masquerade as SQL proof.
New test-file placement, exact fixture ownership and finite gate partition remain
implementation-brief decisions, not releases supplied by this report.

This coherent scope advances successful production cleanup. It does not finish
no-receipt privacy1/transport1/budget-drain3, audit-source Gate B, genuine restart,
target deletion, owner-console reads, installed composition, physical or timed
Phase 1 acceptance. No evidence was rerun or new passing total claimed here.

## Current SHA-256 source inventory

Full paths use the worktree as base. Hashes are observations, not a freeze or
authorization; revalidate before release.

```text
ee11be154dc1202da3912789e4aeb6cf7c4fa4441102ca97f6b2970cb994cf53  .superpowers/sdd/search-status-receipt-completion-next-source-map.md
b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10  .superpowers/sdd/search-status-task3-repository-blueprint.md
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f  .superpowers/sdd/search-status-private-bridge-execution-contract.md
c6deab2ec244f33bfae14fd047eea94d38b8873f262fe45363c193d0ce57abf4  .superpowers/sdd/search-status-private-bridge-contract-adjudication.md
f495da8ab8ea81843b37aad827ad9cd67141d2ba886b49c3f96e8ac7da2a437c  .superpowers/sdd/search-status-private-bridge-contract-acceptance.md
14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc  apps/core/src/tuntun_core/services/search/operation_handoff.py
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  apps/core/src/tuntun_core/services/search/status_writes.py
7103be636da227086f05171251fa655b2ad4fea7940192e65212f630e64a75de  apps/core/src/tuntun_core/services/search/workflow.py
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
c7014a60fa27ab58140985b9f58b7a85971c647176da07e61d7a04205606da05  apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c  apps/core/src/tuntun_core/services/search/receipts.py
18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35  apps/core/src/tuntun_core/services/search/route_authorization.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
70a193c6c3a78bebebc74e8f79d3666f33f97ab13a634693e36087cc12d4439d  apps/core/src/tuntun_core/bootstrap/container.py
28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754  tests/fixtures/search_answer_path.py
580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880  tests/fixtures/search_answer_capture_observation.py
2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934  tests/fixtures/search_answer_direct_capture_probe.py
a30d7007e054ae498408aa4f833e4f5b3486167d39eeaa54e12607be2507de8a  tests/integration/search/test_search_status_answer_path.py
501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41  tests/integration/search/test_search_status_bridge_transactions.py
348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25  tests/integration/search/test_search_receipts.py
e183330691bcea50027216fded292ef79dc1b6a91ce6b21d8b924099f5760abb  tests/integration/search/test_two_pass_search.py
748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff  tests/integration/search/test_search_status_answer_shells.py
3b791a3f56398f511b790cd58972c3919a5d2997f3e9dcd1560323b0ccb00f8d  tests/integration/search/test_search_status_graph.py
1159b4728447d550401a0a9cad9d95b9ad66eadb664fa86d8406571032abe6c8  tests/integration/search/test_search_status_receipt_integrity.py
b63675ddc092b447dab0da4e9939d7f8c5cef75eb5438676b1caa105d68cf89a  tests/integration/search/test_search_durable_subject_projections.py
```
