# B1 repository first-pass / validation implementation

2026-09-23. Bounded implementation under the explicit root runtime release.
This report concerns repository transitions only; it does not accept full B,
workflow cleanup, C, D, installed/home gates or Phase1 delivery.

## Ownership, source scope and implementation

The exact two baseline source hashes matched the released brief before editing:

- apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py:
  9d94854de1fc0d512b0cf517937441ef1c92213b23af35e8c077f8b01451bf42.
- tests/integration/search/test_search_status_validation_transitions.py:
  e441d9c1bede5a6b0514b7afccbf8d76ad329968163b168c3cab77aece0e2bf7.

Their original dirty bytes were copied before the first test run into
search-status-firstpass-validation-repository-before/ alongside this report.
Existing unrelated dirty source was not edited. No Git writes, external activity,
installation, child agent, process discovery or process termination was used.
Runtime used the existing worktree .venv and private synthetic SQLCipher/native
privacy fixtures only. Each test/static launch followed terminal acknowledgment
of the previous runtime handle; every live handle was sent immediately to root.

Only transition_in_uow and its private _record_active_candidate helper changed
in production. The existing public signatures, ownership bridge, installer,
schema, allocation, _prove, _state, selection and shared source verifiers
are unchanged. The expanded persistence/257-item gate was therefore not invoked.

The closed active relation now supports reserved -> first_pass with v=false,
first_pass -> validating with v=true, and exact same-phase refresh across all
five active phases. The genuine original worker claim still precedes all source
reads/writes. Captured key/revision, actual admitted turn/session, complete
coverage, current pointer, current/index copies, phase source proof, receipt
absence, cleanup=false and trusted time are checked before the first CAS.

First-pass accepts actual consumed claim_begun accounting without adding call
or ledger IDs to the status permit. Validation reopens canonical route and real
accounting and requires settled/finished/succeeded, non-null call/ledger/settled
time and equality of the complete four-source tuple. Receipt/audit IDs cannot be
introduced. Validation refresh repeats those predicates and preserves the exact
validation bit and source tuple.

The current CAS advances the captured revision once. A bound new-route index is
updated in the same original transaction with the identical resulting phase,
validation and revision and exact old operation/sequence/revision, route,
reservation, turn, phase, validation and absent-receipt predicates. Both writes
require real rowcount=1. Reopened resulting copies/source proof precede candidate
recording; the helper now carries the actual validation bit. Only real original
commit, full exit and bridge acknowledgment advances the loop cursor. Genuine
rollback retry retains the exact token, sources, key and revision.

## TDD and activated draft correction

The transferred 49-case/10-function draft was actually executed before any
production edit. Baseline RED: **37 failed, 12 passed**, 1 dependency warning,
27.78s. Most failures are SearchStatusWriteConflict: unsupported_transition
at baseline repository line 721 while entering first-pass. The real SQL fault
cases also failed their observed-update assertions because that guard prevented
reaching the current/index statements. Validation-negative cases depending on a
genuine settled donor/first-pass predecessor could not reach their target branch.
These were missing implementation prerequisites, not positive coverage claims.

The first implementation run reached **48 passed, 1 failed**, 1 warning, 50.89s.
The remaining failure was a defect in the activated draft: its positive selection
assertion attempted to return the non-allowlisted SearchStatusEvidence dataclass
from native run_sync. repository_facade._reject_worker_result correctly raised
_RejectedDeferredResult: unit-of-work operations must return a synchronous data
value after the genuine transitions and acknowledgment had succeeded.

The correction keeps every selection assertion inside the real read worker and
returns None through the unchanged native boundary. No facade, fixture or source
policy was modified. The draft's module description was updated to reflect its
explicit activation. Ruff mechanically formatted this originally held file;
an existing E501 SQL literal was wrapped without changing its content. No test
was skipped, marked xfail, weakened, or counted from fixture lifetime cleanup.

Final focused run on final bytes: **49 passed**, 1 warning, 37.27s. This includes
genuine consume -> first-pass -> financial settlement -> validation, exact
current/index/cursor assertions, foreign task and copied token rejection, close
before claim, non-success/incomplete accounting, foreign genuine source IDs,
unexpected corrupt receipt presence, real SQLite zero-row/abort rollback plus
same-token retry, first-pass/validating refresh, and persistent SQL drift rejection.

## Actual commands and terminal ledger

All paths below are relative to
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
No uv run, install or broader discovery was used.

The focused command was identical for all three runs:

```sh
.venv/bin/python -m pytest -q tests/integration/search/test_search_status_validation_transitions.py --tb=short
```

| Stage | Exact live handle | Launch / terminal chunks | Result |
| --- | --- | --- | --- |
| Baseline RED | 79009 | 6141a9 / a824e8 | exit 1; 37 failed, 12 passed; 27.78s |
| Initial implementation | 11458 | ba310e / 533091 | exit 1; 1 failed, 48 passed; 50.89s |
| Source-aware mypy | 83709 | c11568 / db8e2b | exit 0; 1 source file clean |
| Final focused | 69265 | 16af20 / 75960b | exit 0; 49 passed; 37.27s |
| Related regression | 75893 | 675bc6 / 20e87a | exit 0; 470 passed; 172.14s |

Mypy command:

```sh
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

It reported Success: no issues found in 1 source file, with the existing note
about unused LocalAuthentication configuration. No other private source type
needed modification. Final repository bytes were unchanged after this check.

Mechanical formatting command (996958, terminal exit 0):

```sh
.venv/bin/ruff format apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_validation_transitions.py
```

It reformatted the test and left the repository unchanged. Initial Ruff check
in a32f7e reported one E501 at the draft's SQLite trigger read; its following
format check passed. That shell's final exit 0 did not mean the lint check passed.
After wrapping the string, final check/format check in 2fc3e8 both passed, exit 0:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_validation_transitions.py && .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_status_validation_transitions.py
```

The related regression command names the exact ten released files, executed
serially by a single pytest process:

```sh
.venv/bin/python -m pytest -q tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_status_budget_shell.py tests/integration/search/test_search_status_route_writes.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_status_route_policy.py tests/integration/search/test_search_status_start_replay.py tests/integration/search/test_search_status_workflow_shell.py --tb=short
```

All focused runs emitted the existing LangChainPendingDeprecationWarning about
the future default of allowed_objects in langgraph checkpoint serialization.
The related gate also emitted this one warning. It was not suppressed or treated
as evidence of a new source failure. Final bounded runtime total: 519 passed
across the disjoint focused49 and related470 commands. The separate known
lifecycle failure cases are not part of this released ten-file list.

## Artifact contract and independent correspondence

Final repository SHA-256:
f1a445ded5198f5447d5de7f4f716b89161b8007f5dc47daaca4c9c345a12a92.
Final test SHA-256:
7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503.

search-status-firstpass-validation-repository-implementation.delta.patch is
the full-context (U10000) dirty-before-to-final delta for both released sources,
not a Git-baseline diff or summary. It has 2,428 lines and SHA-256
d04dd28cc3a0d7c7b240f3a7a2f0a77aee8cab57aacf460d5d2d9c6933e01d19.
The sibling implementation manifest records both before images, both final
sources, this report and the full patch. Independent correspondence check a74be1
terminated exit 0: copied both saved before images into a fresh mktemp directory,
applied the full patch with patch --batch -p1, compared reconstructed bytes with
both actual final sources using cmp, and independently hashed the reconstructions.
Both hashes match the final identities above. The verification copies remain at
/private/tmp/search-status-b1-verify.rv5kAI; no cleanup was performed. A fresh
manifest check at handback additionally verifies all delivered artifact identities.

## Remaining obligations and handback

B2 remains the actual workflow/orchestrator integration: genuine authorization
ordering, first-pass acknowledgment before provider dispatch, settled-success
preflight with retained captured fence, validation acknowledgment before source
validation, cancellation/partial-entry/unknown-outcome shells and retained full
tuple through all branches. This repository test's _attempt is a test-only
exerciser, not a shipped workflow shell or full authorization proof.

C remains the owned receipt producer/signing/binding and exact replay path,
normal and both limitation branches, authentic successful unexpected receipt
coverage and source-backed terminal receipt behavior.

D remains full cleanup/lifecycle/terminal/publication/startup/owner/API/UI and
acceptance. The two known unsent-route lifecycle failures remain genuine open
obligations: test_search_route_persistence.py's
test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity
[False/True], previously failing at line594 with retained index count1 vs0.
That file was not in the released ten-file B1 regression list and was not rerun
here. No exception, waiver or green status is inferred for those failures. Gate B
and all standing external/installed/robot/VPN/major-policy holds remain in force.

All Python/SQL/test/static handles are terminal. The two sources and all report,
before-image, delta and manifest artifacts are frozen and returned to root with
sole runtime ownership. No further source/runtime work is retained by this agent.
Root owns independent review and fresh risk-proportionate verification. There is
no unaddressed B1 implementation dependency discovered by this work; B2/C/D and
the failed lifecycle cases above remain uncompleted obligations.
