# Increment A workflow producer shells — source-only preparation

2026-09-23. Status: **HELD / UNEXECUTED**. This is test preparation, not
behavioral RED/GREEN, collection evidence, static acceptance, or a runtime release.
The route author remains the sole Python/SQL runtime owner.

## Scope and exact inputs

Verified task brief SHA256
`5f0e578539efb8a19ba84942a072cfdd730550c2396d9e63accf5d87b53608b8`.
Read the full root adjudication/gate-order notes, preparation report sections
2–4 and 7–8, source-writer interface section 3, and private bridge contract
sections 2–4. Inspected the actual workflow constructor/decide/_decide, handoff
begin/check/failed/_request/_clean and status APIs, bridge issuance/ack/retry,
native sync/async entry/exit/close, repository start/transition/CAS, and existing
owned budget/route shell fixtures. No held graph or start-replay draft is imported.

Controlling identities:

| Input | SHA256 |
| --- | --- |
| search-status-workflow-validation-root-adjudication.md | 2afd3d8711af01ba825e5ddf0aafaf1dc8acb4e0bdfd75a6cecfee89fd656510 |
| search-status-route-workflow-gate-order.md | cef7b81e444ded38f48573c75b85d04682bcc936841f10724c4f35d334d1267b |
| search-status-workflow-validation-preparation-report.md | 5a0c1be8e7e0aa514a90e190a3116f3f23f6c98c2c0866b4d905bab247e2d780 |
| search-status-source-writer-interface-report.md | ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1 |
| search-status-private-bridge-execution-contract.md | ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f |

## Source-counted proof matrix

**47 cases / 10 test functions**, counted manually from literal parameter
products. Every case is UNEXECUTED. These are intended assertions, not observed
runtime outcomes. The actual persisted initial phase is `starting`; “started”
means the acknowledged start operation.

| Test suffix (all in the one new module) | Cases | Intended proof |
| --- | ---: | --- |
| real_start_then_decision_originals_and_acknowledged_rows | 1 | Real begin; original start and separate decision commits/full exits/acks; actual starting0/deciding1 rows and cursor; exact original admission/time; retained token/key; household sequence remains 1; actual run_sync returns None. |
| public_decide_orders_real_shells_and_preserves_failed_close | 3 | Authority-stop / storage-start / storage-decision. Observing class wrappers call real shells; authority observing wrapper calls its existing decision-only fixture port only after both real acks, then deliberately raises outside no_web mapping. Storage failure never reaches authority, produces no result or retry, and real failed-close remains CLEANUP_FAILED/pending. |
| write_faults_use_actual_original_candidate_and_ack | 2 × 5 = 10 | Each shell: before-worker failure; actual source/CAS failure; real task cancellation after real repository candidate; lost committed delivery; cancelled committed delivery. Native original terminal outcome/full exit plus already delivered bridge ack/cursor establish result. Start rollback retry uses actual status_retry and the identical token. |
| partial_entry_native_close_recovers_same_original_before_primary | 3 | Start/decision/read: actual native BEGIN succeeds then entry raises; first real connection close fails; actual same-original/same-task aclose recovers before primary delivery, with no __aexit__/bind/claim/ack/callback. Unbound write acknowledgment remains unclaimed, never rollback authority. |
| primary_survives_secondary_faults_opaquely | 2 × 3 × 2 = 12 | Each writer, callback-result failure/cancellation, secondary full-exit error/ack error/persistent native close error. Hostile primary str/repr/add_note and secondary str/repr cannot replace primary; incomplete original remains fenced; explicit later real recovery occurs before test assertions finish. |
| unknown_or_incomplete_commit_stays_fenced | 2 × 2 = 4 | Real driver commit then lost driver delivery yields unknown; actual committed original with native close failure remains incomplete. Real bridge refuses retry/new mutation/committed-start read. No status lookup or SQL presence resolves unknown. Same-task completed exit permits explicit later committed acknowledgment only for the known committed original. |
| read_shell_checks_original_admission_around_full_read_exit | 2 | Start-only / later real decision. Real owner lookup before and after actual verifier/read/full exit; exact original tuple and key; no claim/bind/ack/retry/candidate/commit/status mutation; later most-recent decision ack need not equal retained start. |
| read_faults_and_owner_closure_never_repair_or_mutate | 6 | Actual SQL read error; worker cancellation; worker cancellation plus partial exit; partial exit alone; real owner close during worker read; real owner close after full exit. Read cancellation identity is retained; recovered exit precedes return; no mutation or repair; actual close stays pending. |
| entry_before_begin_is_unclaimed_never_rollback_proof | 3 | Start/decision/read native connection acquisition failure. No bind, claim, worker, __aexit__, or acknowledgment; actual original exits; never-bound tokens cannot retry on invented rollback proof. |
| cross_task_record_possession_cannot_run_real_shell | 3 | Start/decision/read invoked from bounded foreign task holding real record/token. No task-owner substitution, no SQL/cursor change; rejection task always drained/retrieved. |

Total: 1 + 3 + 10 + 3 + 12 + 4 + 2 + 6 + 3 + 3 = **47**.

## Fixture and proof provenance

The module constructs a real ControlledSearchWorkflow through its required
constructor, using the exact original `database.factory` object, one actual
_SearchStatusBridge and its actual worker facet/repository. Its handoff is made
by production workflow construction. Owner begin runs inline in the test task.
No object.__new__, fake permit/owner/UoW/outcome/ack/candidate, copied token,
instance shell replacement, or successful direct-repository substitute is used.

The existing database/route_clock fixtures are explicitly re-exported from
test_search_status_budget_writes.py (SHA256
`fa9b2117eff273c825d673c15dc2e1c6db8819febf1cd63dbcfba514132cbd85`).
That private SQLCipher recipe uses real tmp_path, 0700 directory, fixed synthetic
key, actual migration/engine/factory, native factory close/engine disposal, and
its own scratch-file teardown. Preparation did not execute that recipe.
tests/fixtures/search_status_owned.py (SHA256
`e9c821aad07b269c885d60a8d8149b66bf1ea4076f861a62cad1d50c9df8a5c8`)
provided ownership/lifetime reference only; its abbreviated shell is not used
to establish expected production behavior.

Only the production legacy-coverage installer prepares SQL. Every positive
status allocation/transition goes through actual workflow start/decision
shells. SQL reads return permitted primitive tuples. Factory instrumentation
returns exact native originals without wrappers; run_sync instrumentation
observes actual None callback returns after the real quarantine.

The existing composition fixture supplies unrelated decision-only ports and
ProviderTurnContext. No successful provider result, route, terminal, cleanup,
no_web, settlement, or receipt provides authority. The authority stop explicitly
happens after real acknowledged states and after calling the existing prepare
fixture method. It prevents downstream synthetic route/answer fixtures being
used. The two cleanup ports deliberately raise; actual failed/_clean logic runs.

Negative source/CAS instrumentation calls actual Connection.exec_driver_sql:
start's INSERT targets an absent scratch table and gets a native SQL error;
decision's actual CAS gets an added false predicate, a real zero-row result,
and the actual repository conflict. Neither returns a fabricated CursorResult
or writes a positive fixture status row. Unknown commit instrumentation calls
real Connection.commit before raising; it never edits native outcome fields.
Cancellation calls the actual owner task.cancel while a bounded worker barrier
waits for loop release after the real repository candidate has been recorded.

Read tests forbid mutation APIs and observe actual SQL. Real close uses
handoff._request, never a private closing-flag assignment. Pending cleanup's
existing task is drained after fault restoration and producer quiescence; its
real error is required. Native aclose and lease.finish_body in finalizers are
lifetime-only cleanup. They cannot satisfy preceding acknowledgment/recovery,
durable cleanup_complete, retirement, or successful operation assertions.

## API prerequisites and limitations

The inspected frozen workflow source lacks required constructor parameters
`uow_factory/status/status_repository`, private retained
`_uow_factory/_status_repository`, and adopted shells:
`_start_status(record, *, ownership)`, `_enter_decision(record)`,
`_read_committed_start(record, *, ownership)`. The actual handoff/bridge and
repository also lack `_status_committed_start` / `_committed_start` and
`verify_started_in_uow`. These are implementation prerequisites, not behavioral
RED. The constructor intentionally fails early until genuine production wiring
exists. No conditional skip, compatibility dependency, permissive fallback,
dynamic shell installer, or fake successful fixture bypass hides that absence.

The signatures follow the root-adopted brief exactly. The read test requires the
post-read owner check after full native exit. Its current close rejection
expectation follows actual handoff.check's _SearchOperationClosed; review against
the adopted implementation must preserve genuine owner rejection rather than
weaken it to successful read.

The draft exercises positive immutable START retry inside the same private body
boundary after actual rollback and explicit status_retry. It does not invent a
decision replay API: adopted _enter_decision has no ownership parameter, and
current bridge status_mutation cannot remint after rollback. Decision rollback
checks reject fresh issuance and assert no automatic second transaction. A
positive same-token decision continuation is NOT claimed here. Any requirement
for that continuation needs an adopted production seam rather than substituting
a test writer. Escaped public decide failures use actual failed-close and are
not retried.

Graph identity/closed-disabled composition and comprehensive committed-start
protocol/tuple corruption matrices remain in the separate held graph16 and
start-replay36 drafts. This draft does not import or activate those files.
No authentic terminal replacement/read fixture exists in A; no terminal-null
session, successful completion, provider settlement, first-pass/validation,
receipt producer, publication, no_web, Gate B, installed/home, or full workflow
acceptance is claimed. Later B/C/D and all outstanding genuine gates remain.

No syntax/import/collection/type/lint/test check was run, so ordinary fixture,
syntax, or assertion corrections may still be needed after exact-hash handoff.
Such initial prerequisite/fixture failures must be separated from actual
behavioral RED. __test__ = False is solely the collection hold and does not make
module imports safe.

## Deliverables and preservation

New test:
`tests/integration/search/test_search_status_workflow_shell.py`
SHA256 `a4d7d407b8f0bf7b0f31182b207f5ea8c77586994e03ab7a5f51aa6a84395c1c`.

New report:
`.superpowers/sdd/search-status-workflow-shell-preparation-report.md`.

New full-context new-file delta:
`.superpowers/sdd/search-status-workflow-shell-preparation-v1-new-files.patch`.

New hash manifest:
`.superpowers/sdd/search-status-workflow-shell-preparation-v1.sha256`.
The manifest hashes the test/report/delta and records all 15 preserved route
source hashes. The patch contains complete new test/report additions; the
manifest does not recursively hash itself.

All 15 actual route-owned file hashes match
search-status-route-writer-implementation-manifest.json at this preparation
freeze. No existing source, test, fixture, held draft, or preparation artifact
was edited. No Git command, stage/commit/merge/push/PR/new worktree, Python, SQL,
import, collection, lint/type/static gate, test runtime, child agent, network,
install/download/sync, process discovery/kill, installed data, Keychain,
credential, device, SSH/VPN/Reachy, or cleanup action was performed.

Only textual source reads, manual analysis, apply_patch creation/revision of
these new owned files, and SHA256 calculations occurred. Ownership is not
transferred by this report: all 47 cases stay held until explicit root handoff.
