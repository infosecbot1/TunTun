# Route original shell — frozen source-only preparation

2026-09-23. **9 test functions / 40 source-counted parameter cases, ALL
UNEXECUTED.** No Python, SQL, imports, collection, static checks or production
execution occurred. This is a draft handoff, not RED/GREEN, runtime acceptance,
route implementation release, or Task 3/Phase 1 completion.

Owned new draft: `tests/integration/search/test_search_status_route_shell.py`
(678 lines). Its temporary `__test__ = False` is NOT import safety or permission.
Nobody may import/collect it until explicit future route runtime handoff. The
future owner must capture this exact before-image, remove the flag, establish
intended collection, distinguish missing prerequisites from behavioral RED, and
run the released TDD and integration gates. There are no skips/xfails.

## Requirements and inspected source

Initial preparation brief SHA-256:
`7410fe565fc9216ba0fa3a1a2ab4b9a8342e0eb66221c2603e33bdd4e48a1da4`.
Root's corrected worker-claim coverage assignment was read and incorporated;
current preparation brief SHA-256:
`2ee2f02e86df9b2740b77a0bf99f0f500ebbde7613d493e35dccbf3ffca10b93`.
Current route implementation brief, including root's explicit incomplete-entry
recovery amendment:
`3e0f22962fd374d7b4ddcffb0c46b322d27cc821bf4a9aab907be1ae71a5fb8b`.
Unchanged root-owned core draft:
`2544a379d2dcd25e92e0dfd606cab606d168154bdba2aab4769b300878080a55`.

Read the complete route brief, retry preparation/adjudication, core draft,
amendment report and root review; source-writer interface report/adjudication;
blueprint sections 4/6/10; budget independent review I1; genuine budget shell
source (including the subsequently corrected partial-entry case); shared
`search_status_owned.py`; actual adapter/source persistence, handoff bind/ack/retry,
bridge claim/ack/retry, native sync and async entry/exit/commit/recovery, and native
post-BEGIN regression. The dispatched-subagent exclusion in using-superpowers
applies. TDD anti-pattern and verification guidance informed real seam selection
and evidence limits; the task's explicit source-only hold controls execution.

## Exact source-counted coverage

| Draft function suffix | Cases | Contract assertion drafted |
| --- | ---: | --- |
| actual_route_worker_cancellation_drains_before_ack | 2 | Actual test-task cancellation while genuine callback or commit worker is in flight; bounded barrier; callback completion before real ack; rollback/commit distinguished from cancellation. |
| route_result_delivery_loss_retains_real_original_outcome | 4 | Callback-result vs commit-delivery loss, each ordinary failure/cancellation; real rollback same-token resume or committed pure read. |
| route_primary_survives_exit_ack_or_native_recovery_failure | 12 | Both delivery stages x failure/cancellation x exit/ack/native-recovery fault; primary identity retained, secondary payload absent from notes, unresolved originals fenced until explicit same-original recovery. |
| route_preclaim_failure_has_no_ack_claim_or_retry | 4 | Entry vs bind x failure/cancellation; no source SQL/claim/ack, only successful entry gets __aexit__, no invented rollback/retry. |
| route_partial_entry_recovers_same_original_before_return | 2 | Write and committed-read wrappers: real BEGIN, entry primary, one-shot native connection-close failure, original/task identity and lock retained, wrapper aclose completes before return; unbound write never acknowledged and read keeps exact write ack. |
| route_unknown_commit_and_incomplete_exit_remain_fenced | 3 | Actual driver commit then failure produces unknown with complete/incomplete exit; actual committed plus incomplete exit; recovery preserves unknown, only known committed plus complete exit can acknowledge. |
| route_close_linearizes_at_genuine_worker_claim | 2 | Genuine close-before-claim vs claim-before-close loop/worker barriers; actual rollback/no writes vs committed canonical source/current/index; already-delivered original acknowledgment inspected before cleanup; later body writes/continuation reject; existing failed cleanup owner drains with a bound. |
| route_committed_read_fault_keeps_exact_write_acknowledgment | 9 | Real worker failure, callback failure, callback cancellation and real worker cancellation, each with/without exit failure; exit-only fault; one-shot recovery finishes before return, later exact read works. |
| route_assertion_failure_restores_faults_and_drains_original | 2 | Intentional bounded worker-barrier assertion and postcondition assertion while native exit remains incomplete; restored hooks, exact factory original/task, genuine finalizer close observed. |

Arithmetic: 2 + 4 + 12 + 4 + 2 + 3 + 2 + 9 + 2 = 40. This is literal source counting,
not pytest collection or execution. The root core draft's 52 cases are separate
and are not included in this count.

## Genuine mechanics and assertion boundaries

The draft imports root-owned `_reserved_route`, `_seal`, `_adapter`, `_persist`,
`_assert_bound`, `_snapshot`, `_sql` and `_no_preparation`; it does not copy finance,
source construction or install recipes. `_owner` is entered inline in the actual
test task through an async context manager. The actual factory returns actual
`AsyncUnitOfWork` objects; the list observes identities only. No substitute owner,
outcome, candidate, status row or source proof is created.

Only the existing budget shell's pure `_worker_loop_action` barrier is reused.
It runs the cancellation/assertion on the loop, releases the worker with an
existing bounded Event wait, and cancels pending handles in finally. There are
no sleeps, helper owner tasks, timeout-as-success assumptions or cleanup-task
rescue. Real route bind and read verifier hooks call their genuine implementation;
commit faults call the genuine driver/native commit before losing delivery.

Partial entry faults call genuine sync `__enter__` first, then raise. Native
`__exit__` actually rolls back and its first `Connection.close` fails; subsequent
same-original `aclose` uses native sync `close`, which retries that SAME connection.
The test expects two connection-close calls, not two sync __exit__ calls. It checks
original identity, actual owner task, incomplete outcome and lock before recovery;
complete outcome, absent sync handle and unlocked factory before wrapper return.
Tripwires record even swallowed illegal bind/claim/ack/exit/callback calls. Never
calling acknowledgment on this never-bound original is deliberate.

`_resolved` performs the retained genuine route-attempt lookup before any test ack,
so missing wrapper acknowledgment cannot be hidden by assertions. Explicit later
ack appears only for actually bound originals after injected ack failure or
deliberately persistent incomplete exit. The ordinary case finalizer never
acknowledges. The claim/close case additionally reuses the root-owned
`_close_originals_and_drain_cleanup` helper: after real original close, it may
idempotently acknowledge the actual bound permit, suspends the actual body/status,
always signals producer quiescence and bounded-waits ONLY the existing cleanup
owner. The test asserts the already-delivered genuine acknowledgment before that
helper runs; it requires the cleanup owner's actual _NoResources error.

Every success-capable committed replay uses no-preparation and no-write-authority
tripwires (claim/bind/ack/retry/commit/first-persist), captures SQL writes, compares
full canonical sealed bytes, checks unchanged snapshot/cursor and original write
outcome, then invokes the core real source/current/index verifier. Read fault
cases also retain the exact permit identity and original write outcome.

All test scopes restore faults before same-task teardown closes the exact route
and budget originals. The two intentional assertion cases exercise this finalizer
in source. Its future runtime proof is still required. `_NoResources` remains
unchanged and failing; there is no successful cleanup, finish, retirement, live
consent or emitted-source attestation claim. Shared synthetic signed finance and
canonical route fields are persistence fixtures, not full policy authorization.

## Prerequisites and intentionally deferred gates

Missing adopted route APIs remain prerequisites: sealed permit `_route_input`,
`status_route` and `_status_route_attempt`; mandatory adapter status/repository
constructor and handoff/record/ownership arguments; `_resume_issued` and
`_read_committed_issued`; the actual source require/insert kernels; mandatory
source callback claim and route `bind_route_in_uow` / `verify_bound_route_in_uow`.
The draft requires their exact adopted behavior and does not add alternate APIs.
Current production adapter still lacks these mandatory dependencies/operations.
Native original outcome/aclose mechanics already exist; no native changes are
requested by this draft. Future activation must use the accepted final budget
fixture and preserve its sole runtime ownership until explicit handoff.

Core source/CAS/tamper/substitution/replay-damage/owner-close/supersession cases
are not duplicated here. Inspection of frozen core2544a379 corrected the initial
brief's mistaken attribution of worker-claim races and retirement to that core
draft. Root assigned the TWO actual worker-claim races to this shell file in
brief 2ee2f02e; they are included in its 40 cases above. Actual retirement/full
lifecycle coverage remains mandatory later and is NOT covered by core's 52 cases
or this shell draft. No fake durable completion stages retirement; no core edit
was made.

Real policy+budget+adapter timing and outcome-specific abandonment, denial,
mandatory owner forwarding, all caller signature migrations, predecessor0022,
production same-bridge composition, affected existing route/policy/status/budget/
persistence gates (including both 257 cases), Ruff/mypy, independent review and
fresh root runtime verification remain required. So do actual route removal,
receipt/validation/terminal/completion/lifecycle/restart/committed-start recovery,
workflow/owner/API/UI, Gate B, commissioning/soak/trial/release and the full objective.
This preparation does not relax any Git/install/external/network/credential/
installed-database/robot/VPN/process/cleanup/major-policy hold.

## Frozen artifacts and ownership handback

Draft SHA-256:
`2975c09a41c19b10f6427576829682bfa4982029af5f261ef9d05fb195ebf8f6`.
Full-context new-file delta (681 lines):
`search-status-route-shell-preparation-v1-full-context.patch`, SHA-256
`88e82a70119db13884e77ae932ecfb7517f58d35381d7290ac29b95ab5764c76`.
The new `search-status-route-shell-preparation-v1-sha256.txt` manifest records
draft/delta/report/brief/core identities. Delta is a plain diff from /dev/null;
all artifact writes used apply_patch. Read-only shell/source/diff/hash commands
were used, with no imports, runtimes, static tools, Git or external actions.

Only the named new shell draft and these preparation artifacts were written.
Draft/report/delta are frozen and handed to root; no further edits until requested.
