# Real owned route writer — independent spec and quality review

2026-09-23. Source-only review of the frozen, dirty-before → final increment.
This is not merge approval, production readiness, final route acceptance, a
runtime handback, or release of workflow increment A.

## Verdicts

- **Spec compliance: PASS for the explicitly released bounded route-source
  implementation.** No Critical or Important defect in that bounded source
  contract was identified. Full integrated acceptance remains OPEN: the actual
  composition and lifecycle failures below are not waived.
- **Code quality: APPROVED for that bounded source increment; NEEDS FIXES for
  integrated acceptance.** The source uses authentic owner capabilities, exact
  source verification and original-transaction outcomes consistently. It does
  not establish a usable complete production workflow yet.
- Findings: **0 Critical, 2 Important, 1 Minor**. Both Important findings are
  current, independently source-confirmed integration gaps, not hypothetical
  prerequisites. There are **0 identified route-source blockers** to the
  gate-order review stage; this statement itself grants no release.

## Exact review basis and limits

Read the complete 19,567-line full-context task delta, rereading tool-truncated
portions. This is not a HEAD diff: base/current HEAD are both
`f779ee813929fdcf142d4adc681d2704c83f3a09`, with preexisting dirty work.

- Patch: `search-status-route-writer-implementation-full-context.patch`, SHA-256
  `a74f396d1bde63f7a89b1486c688b5a93065d1c33255080b6fde81477104b4a7`.
- Fifteen-file manifest: `search-status-route-writer-implementation-manifest.json`,
  SHA-256 `ec0e4dc5bf41aca513c05ef55f755c49af2963e92d5fa40f1d986cd57f451b28`.
  Root's verification of all before/final hashes is supplied provenance, not a
  claim that this reviewer reran those checks.
- Caller inventory SHA-256
  `46f822141d0ed2df375c22cfedc66618a1b4a0d686afa9d5a5c458288540c04a`.
- Governing implementation brief `86fc641b`, runtime handoff `a93139ac`, review
  brief `27606475`, and explicit gate order `cef7b81e`; route-retry adjudication
  and preparation, source-writer adjudication/interface requirements, repository
  blueprint sections 4, 6 and 10, and the full author report were consulted.

All source/test paths below are worktree-relative. The reviewer ran no Python,
SQL, imports, collection, tests, static checks, runtime/process operations or
external actions, and changed only this report. No children were spawned. Test
results below are author-reported terminal evidence, checked for consistency
against the reviewed test/code paths, not independently reproduced results.

## Important findings

### I1 — The actual production owner/writer graph is still unconstructable

Locations: `apps/core/src/tuntun_core/services/search/workflow.py:798`;
`apps/core/src/tuntun_core/bootstrap/container.py:3098` and `:3099`.

The workflow still constructs `_OperationHandoff` without mandatory `status`.
Production construction of `SearchBudgetService` and `_SqlSearchRoutePersistence`
likewise omits their required status bridge/facet and repository dependencies.
This is executable failure, not merely a typing inconvenience: the covering
run reports all 39 operation-handoff cases failing at the workflow constructor
before their intended ownership/lifetime assertions can execute. The seven-file
source-aware mypy result has five corresponding missing-keyword diagnostics.
The adapter's new mandatory dependency participates in this incomplete graph;
the other missing composition arguments were already present at task entry.

Required resolution: wire the actual one-process graph, with the same intended
bridge/facet/repository identities through the real owner and writers, under
the separately authorized composition increment. Do not add optional fallbacks,
new per-call bridges, ignores or fake owners. Rerun combined static checks and
all affected genuine callers after wiring. Preserve the 39 tests' intended
assertions; constructor failure supplies no coverage of those behaviors.

Gate interpretation: `search-status-route-workflow-gate-order.md` explicitly
permits bounded source review before this work to avoid a circular prerequisite.
It does not make these failures acceptable for integrated acceptance. Root must
still obtain the prescribed terminal handback and fresh verification before
any explicit release of A.

### I2 — Authentic unsent cleanup deletes a newly indexed source without its projection

Locations: `apps/core/src/tuntun_core/services/search/route_authorization.py:980`
and `:1029`; `tests/integration/search/test_search_route_persistence.py:594`.

`release_and_delete_proven_unsent_search_routes_in_transaction` performs genuine
financial release and, where consumed, exact consume-marker deletion, but then
deletes only the canonical route in `runtime_settings`. It does not remove the
new `search_status_route_index` entry or update the current operation's route
pointer/state. The migrated real lifecycle tests expose this for both reserved
and consumed-unsent routes: index count is 1 where 0 is required. Their later
`("closing", None)` current-row assertion is consequently not established.

The lifecycle helper itself is preexisting, but its interaction with the new
route bind creates a real dangling source relation. Source-reopening selection
and recovery cannot treat the retained index/current as valid proof; the
repository's `_household`/`_prove` checks correctly cannot repair this on read.
Leaving a failure visible is correct test practice, not a completed integration.

Required resolution: the separately authorized authentic lifecycle owner must
fence the body and capture the exact source/current-or-index revision, then
atomically combine genuine unsent/released proof, source/index removal and the
specified surviving-current CAS to closing with cleared route pointer. Preserve
reservation/accounting and admission watermark obligations. Do not add observer
repair, broad deletes, synthetic cleanup evidence or a refreshed stale producer
permit. Verify rollback restores the entire relation and rerun both variants
plus applicable legacy/revocation lifecycle obligations.

## Minor finding

### M1 — The recorded regression gate is not warning-clean

Evidence location: `.superpowers/sdd/search-status-route-writer-implementation-report.md:213`.

The covering run records an inherited LangChain `allowed_objects` deprecation
and a pytest assertion-rewrite warning for already-imported
`tests.fixtures.provider_routes`. These are not evidence of a route ownership
defect, and this review did not independently reproduce or diagnose their full
origins. They are nevertheless real verification hygiene debt: the latter means
assertion rewriting was unavailable for that already-imported module, and both
obscure the signal of new warnings. In the appropriate authorized scope, inspect
the exact warning locations and fix import/plugin registration order and the
deprecated configuration/API usage, then rerun the affected gate. Do not hide
them with blanket warning suppression or report a clean warning-free run.

## Source contract and quality strengths

1. **Actual owner before mutation.** `operation_handoff.py:166` checks canonical
   bounded bytes and the route/household/turn/session/admission relationship
   before minting. `_status_route_attempt` at `:201` uses the real current deciding
   owner. `status_writes.py:550` and `:574` retain exact capability identity,
   captured key/revision and body ownership. New body/cleanup issuance clears
   only resolved stale route acknowledgement; pending originals stay fenced.
   Generic mutation issuance cannot substitute for a route-specific permit.

2. **One atomic source relation.** `route_authorization.py:1535`, `:1567` and
   `:1606` seal and revalidate the full contract, reject any existing source
   even if identical, demand source INSERT rowcount one, and claim the real
   permit before source mutation. `search_status_repository.py:511` validates
   complete coverage, exact current key/revision and allowed reservation, opens
   authentic accounting, inserts the index and CASes current in the same
   callback, then reopens the resulting relation before recording a candidate.
   The current/index revision advances exactly once; a callback result alone
   cannot advance the owner's durable cursor.

3. **Original transaction outcome, including partial entry.** The write shell
   at `container.py:1725` retains the lexical original, binds only that original,
   and conditions success on actual committed outcome and complete exit. Its
   recovery is outside the successful-entry branch. Bind/partial-entry failure
   does not manufacture acknowledgement or retry authority. Primary errors
   survive secondary exit/recovery/acknowledgement faults with opaque notes.
   The real-UoW shell tests exercise worker cancellation, lost deliveries and
   interrupted partial-entry/exit recovery rather than fabricated outcomes.

4. **Retry and replay remain private and bounded.** `_resume_issued` at
   `container.py:1800` accepts only the retained same-owner attempt. Proven
   rollback can reuse its exact input; committed replay at `:1819` is a pure
   exact-key/revision/source verifier with no claim, bind, commit, rewrite or
   allocation fallback. Post-read owner/permit revalidation fences close or
   supersession. Failed read delivery does not erase the committed write proof.
   `search_status_repository.py:606` verifies historical source relation without
   changing it into new live authorization. No public/automatic retry was added.

5. **Policy keeps finance and route authority separate.** `workflow.py:887`
   forwards the actual handoff/record. `mode_policy.py:219`, `:239` and `:302`
   retain that body across genuine reservation, validate exact result identity,
   deny before route mint, and capture route time after acknowledged reservation.
   Only lookup of that exact permit's completed rollback selects abandonment.
   The existing real release proof is still necessary; an exception, invalid
   result ID, SQL absence or public re-decision is insufficient. Secondary
   cancellation during release cannot displace the first ordinary route error;
   direct route cancellation still propagates normally.

6. **Adversarial tests preserve the intended proof.** The full delta includes
   canonical premint rejection, genuine zero-row source/index/current faults,
   changed-input and copied/foreign/wrong-task permits, stale revision/close,
   source tampering, read-only replay failures, initial time ordering and
   expired-source cases. Supersession/plan fixture corrections retain the real
   slot's fences; plan resumption occurs only after suspended-state assertions
   for lifetime teardown. The predecessor fixture shares the canonical source
   kernel before genuine consume without fabricating a pre-barrier status owner.
   Decision-only policy stubs are explicitly limited to decisions, supplemented
   by actual policy/finance integration tests. The two lifecycle failures remain
   asserted rather than skipped or rewritten into fake success.

## Named checks outside the task delta

Only narrow existing-source checks were made to resolve these specific risks:

- **Could abandonment release arbitrary or already-sent money despite route
  rollback?** Inspected `services/search/consent_budget.py:143` and
  `services/budget/guard.py:1455`, `:1532`. The adapter forwards exact reservation
  and attempt; the guard independently requires real reserved/allowed state
  and no transport or the narrowly proven claim-begun/no-usage case, then uses
  exact row-counted state updates. The policy's new rollback check does not
  replace this financial proof.
- **Could the shared accounting verifier accidentally make replay a fresh
  expiry/consent authorization or omit time/financial identity?** Inspected
  `services/search/receipts.py:128`, `:268` and its route/budget checks through
  the controlled one-call accounting branches. It reopens canonical persisted
  route and exact reservation/request/attempt/provider/pricing, requires
  reservation creation <= route issuance <= trusted now, and validates signed
  pricing plus call/ledger/consume shape. It checks stored expiry coherence,
  not live route expiry as replay authority. First insertion separately applies
  the required live prerequisite checks. No new defect found in this coupling.

Within the full-context files, also traced lifecycle deletion into repository
source proof and real composition into mandatory constructors; those are I2/I1,
not a claim that unchanged surrounding systems were comprehensively audited.

## Evidence and remaining gates

- Focused original/core/policy run `10769 / 259b02`: exit 1, **92 passed,
  2 failed**, one warning. Core66/policy21 pass; both failures are I2.
- Covering run `33679 / b66fe7`: exit 1, **679 passed, 39 failed**, two warnings.
  All 39 reported failures are I1 at workflow construction. Other passing
  coverage includes shell40, decision-policy30, bridge/status mechanics,
  transaction outcomes and budget gates. Passing subsets do not validate the
  unreachable workflow behaviors.
- Source-aware mypy `29802 / 73e1e9`: **FAILED**, five missing-composition
  arguments. Ruff check/format-check for the fifteen files is reported green
  (`5aacdd`); neither replaces failed typing/integration.
- At this review's evidence cutoff, author report still identifies
  `13883 / 4b8e4c` as live: the unfiltered persistence62 rerun, including both
  genuine 257 paging cases. No historical result is substituted for that run.
  Final static diagnostics, terminal handback and root's fresh verification
  remain prerequisites; later author appendices require root reconciliation.
- Caller inventory explicitly leaves adapter authorization, accounting,
  execution/provider, receipt, revocation, budget-drain and full workflow
  callers for the real subsequent integration. They are not claimed green.
  Full workflow B/C/D and original lifecycle/recovery requirements remain open.

The bounded source verdict follows the reviewed code and tests, not the
author's self-rating. No runtime authority, full-work acceptance or user
approval is implied by this report.
