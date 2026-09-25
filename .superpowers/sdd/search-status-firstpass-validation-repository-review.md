# B1 repository transition independent review

Spec compliance: **Compliant for the bounded two-file B1 implementation.**
Task quality: **Approved**, with one nonblocking existing verification-noise finding.
Critical: **0**. Important: **0**. Minor: **1**.

This is source-only task review, not whole-branch, full B, cleanup, C/D, or Phase1
acceptance. Root retains sole runtime ownership. No Python, SQL, imports,
collection, tests, statics, Git operations, children, external access, source
edits, or cleanup were performed by this reviewer. Only this report was written.

## Review identities and method

- Read the exact brief `search-status-firstpass-validation-repository-review-brief.md`
  SHA256 `827248b0d088b686350d748e62e2832bfb5bd9b607384aac4e5028d4a6d79734`,
  explicit review release, implementation brief/runtime release, all required
  controlling sections, original preparation report and held-source root handback.
  Applied the task-reviewer spec/quality rubric and code-reviewer severity rubric.
- Read all 2,428 lines of `search-status-firstpass-validation-repository-implementation.delta.patch`
  once in six complete chunks (1–380, 381–780, 781–1180, 1181–1580,
  1581–2000, 2001–2428). No hunk lacked needed context and no
  changed file was reread; focused `rg -n` supplied final source line references.
  The dirty before-images, not HEAD, are the review baseline.
- Independent `shasum -a 256 -c` passed every manifest entry: both before-images,
  both final sources, report and delta. Manifest SHA256:
  `fd89a8feb208d282f4051a52dc58f56c61e2d31a99eb3f68cff360bd33d22c17`.
- Reviewed author report SHA256:
  `096ca3b7cf4bb42d922bb5a780a1f9f6d0a481c376375ef25e5ff82d7204b125`.
  Reviewed delta SHA256:
  `d04dd28cc3a0d7c7b240f3a7a2f0a77aee8cab57aacf460d5d2d9c6933e01d19`.
- Frozen repository SHA256:
  `f1a445ded5198f5447d5de7f4f716b89161b8007f5dc47daaca4c9c345a12a92`.
  Frozen test SHA256:
  `7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503`.

## Spec evidence and strengths

All source paths below are relative to this worktree. `repository` denotes
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`;
`tests` denotes `tests/integration/search/test_search_status_validation_transitions.py`.

- `repository:679`: public transition signature remains intact. The only
  production changes are this method and its private candidate helper. The
  full delta leaves installation, selection, `_prove`, `_state`, accounting,
  receipt verification, source allocation and lifecycle policy unchanged.
- `repository:691`: genuine worker claim precedes every repository read/write;
  captured key/revision, exact event, active phase, body ownership and boolean
  validation constraints are enforced. `repository:724` and `repository:729`
  require complete coverage, exact current cursor and original turn/session,
  then reopen existing source proof before mutation.
- `repository:734`: the closed relation permits only starting-to-deciding,
  reserved-to-first_pass, first_pass-to-validating, and exact same-phase/value
  refresh. `repository:755` reconstructs the phase-appropriate sources;
  `repository:759` accepts authentic consumed accounting for first-pass without
  incorrectly requiring no call. `repository:772` requires finished succeeded
  settlement, real call/ledger IDs and settlement time for validation. Full
  `_SourceIds` equality at `repository:786` rejects receipt/audit additions and
  any retained-source mismatch.
- `repository:792` performs one captured current CAS; `repository:810` mirrors
  phase, validation and revision with exact old key/revision, route, reservation,
  turn, phase, validation and absent-receipt predicates. `repository:839`
  requires actual rowcount one. Reopening household/source proof precedes the
  candidate. `repository:843` now carries the actual validation bit while
  existing nonvalidation callers retain their prior false default.
- `tests:157` checks matching current/index results and unchanged cursor before
  commit, after commit and after full exit, then requires committed acknowledgment
  before asserting the new complete cursor. `tests:371` covers genuine consumed
  first-pass followed by successful financial settlement and exact four-source
  validating evidence. `tests:397` retains every selection assertion inside the
  worker; returning None is a valid correction to the draft boundary failure.
- `tests:453`, `tests:503`, `tests:541`, `tests:596`, `tests:617`, `tests:716`
  and `tests:761` cover token/task/fence rejection, actual close before claim,
  real incomplete/non-success accounting, foreign genuine sources, malformed
  unexpected receipt presence, exact refresh and persistent corruption.
  The source enumerates 49 cases across 10 functions. Outstanding accounting
  is honestly an issuance rejection; the receipt case is explicitly corruption,
  not claimed successful receipt coverage.
- `tests:649` uses actual SQLite IGNORE/ABORT triggers, checks observed driver
  rowcounts, unchanged database/cursor, real rollback plus full exit and removal
  of the transactional trigger. `tests:708` explicitly retries the same token
  and verifies its key/revision/full tuple remains unchanged. No fabricated
  outcome or automatic retry substitutes for acknowledgment.

## Named unchanged-source risk checks

1. **Opaque ownership and candidate/ack/retry authority.** Checked
   `services/search/status_writes.py:250,353,427,695,739,791,870` and
   `services/search/operation_handoff.py:148,253,272,329` beneath
   `apps/core/src/tuntun_core`. Issuance checks actual owner; binding preserves
   original transaction identity; worker claim requires the retained exact
   permit and active transaction; candidate validation checks phase, revision,
   full sources and validation bit. Only fully exited committed acknowledgment
   updates the cursor. Retry requires the same acknowledged rolled-back token
   and unchanged captured cursor; preclaim close revokes the attempt.
2. **No seeded positive predecessor or cleanup success.** Checked
   `tests/fixtures/search_status_owned.py:101,120,163,177,197`,
   `test_search_status_budget_writes.py:77,117,147,195,207,222` and
   `test_search_status_route_writes.py:189,256,268,285,295,308` under the
   integration/search directory. Actual native originals, owned reservation,
   route persistence, installation/start/decision and full snapshot comparison
   support the test chain. `_NoResources` fails deliberately; `tests:58` requires
   cleanup errors when draining actual close and never claims durable finish.
3. **Authentic consume and financial evidence.** Checked
   `services/search/route_authorization.py:1676`,
   `services/providers/call_repository.py:136,170`,
   `services/budget/guard.py:969,1440,1455`, and
   `services/search/receipts.py:128,157,268` beneath core.
   Consumption writes real claim_begun reservation/call/marker rows; mark-sent,
   network-start, attested finish and settlement are production operations.
   Accounting verifies canonical binding, route identity, actual call/ledger
   cardinality, marker, pricing and recorded settlement. No provider network
   call or synthetic VerifiedSearchAccounting replacement is used here.
4. **Native-result fixture correction.** Checked
   `adapters/sqlcipher/repository_facade.py:812,1540` beneath core. Native result
   inspection enforces a closed safe record/data shape. Keeping repository
   evidence in its worker and returning None avoids changing that policy.
   The revised assertions still check revision, phase, validation, four exact
   source IDs and absent receipt/audit (`tests:397`).
5. **State, time, receipt absence and projection consistency.** The complete
   supplied context establishes `repository:1174,1201,1384,1464`: current/index
   agreement, canonical time bounds, no cleanup-complete active state, exact
   receipt-key absence, phase source invariants and allowed reservation proof.
   These shared helpers are unchanged; no widened shared-verifier gate is hidden
   in the task delta. No additional changed-file read was needed.

## Findings

Critical: none. Important: none.

**M1 — Existing verification output is not pristine (nonblocking).**
`.superpowers/sdd/search-status-firstpass-validation-repository-implementation-report.md:136`
reports a LangChainPendingDeprecationWarning in all focused and related runs;
`:111` also reports the unused LocalAuthentication mypy configuration note.
The reviewer rubric requires recording this noise even though this delta does
not cause it. It weakens clean-output signaling, not the demonstrated B1 source
relation. Root should retain these as baseline maintenance items and identify
their owning dependency/configuration before a separately scoped correction;
do not suppress warnings or expand this two-file task to hide them.

## Cannot verify from source / required follow-through

- Author report `:55,63,77,98` reports observed RED 37 failed/12 passed, initial
  48 passed/1 fixture failure, final 49 passed, and related 470 passed. The source
  delta is consistent with missing baseline event support and the documented
  worker-result correction. This reviewer did not execute or independently
  observe those historical handles; report counts are attributed claims, not
  fresh reviewer runtime evidence. Root owns fresh affected execution and final
  Ruff/mypy checks. No result is inferred for root's live20861 handle.
- The author report's patch reconstruction/cmp claim is not independently
  rerun here. Exact current files, before-images, report and delta hashes were
  independently verified; root's recorded correspondence gate remains separate.
- B2 remains required: real workflow authorizer/request ordering, first-pass ack
  before dispatch, captured fence through settled-success preflight, validation
  ack before source validation, genuine cancellation/partial-entry/unknown-outcome
  shells and all branch forwarding. The test-only `_attempt` is not that shell.
- C remains required: authentic owned receipt/signing/binding/replay, successful
  unexpected receipt coverage and normal plus both limitation branches.
- D and complete acceptance remain required: lifecycle, terminal/completion,
  startup, publication, owner/API/UI and remaining caller gates. The two genuine
  `test_search_route_persistence.py::test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[False/True]`
  failures recorded in author report `:177` are open, not expected passes or
  waivers. Their absence from the author's ten-file command grants no acceptance.
- Standing Gate B, external/installed/device/VPN/major-policy and Git holds remain
  in force. No full workflow, branch merge or Phase1 readiness is recommended.

Task-quality reasoning: the bounded change preserves the original ownership and
transaction architecture, expresses a closed event relation with genuine source
proof, and has meaningful atomicity/adversarial tests. No source defect requiring
B1 rework was found; fresh runtime acceptance and the explicitly separate B2/C/D
work remain with root.
