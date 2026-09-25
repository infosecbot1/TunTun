# Owned current-route cleanup integration implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Execute the one coupled implementation unit below; independent source-only coverage preparation may run alongside it.

**Goal:** Implement the real current-route cleanup path, including its ownership, native transaction lifetime, atomic SQL and unowned bypass barrier; retain the full Phase 1 objective beyond this unit.

**Architecture:** The existing cleanup task owns one separate retained route-removal attempt. The existing repository captures and reopens a complete primitive proof through its own bridge facet; the same native original performs deletion, reconciliation outbox, full release and acknowledgement. The mandatory workflow port reaches that path without granting ownership to old turn-ID callers.

**Tech Stack:** Existing local Python 3.12.14 environment, pytest/asyncio, SQLAlchemy, private migrated SQLCipher, existing typed protocols. A preparatory packet's “Python 3.13” description is not an instruction to install or change the interpreter.

## Global constraints

- Work only in /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- No Git writes/stage/commit/merge/push/PR/cleanup. Preserve all unrelated dirty work.
- No install/download/sync/uv run/network/listener/SSH/VPN/Reachy/provider/native capture/installed DB/Keychain/real credentials.
- Use apply_patch for edits, including before-images, reports and diff artifacts. Existing formatting commands are allowed.
- One implementation agent exclusively owns all source/test edits and all Python/test/static runtime during this task; root and other agents are source-only.
- Use actual migrated private SQLCipher, real signed start/reserve/route producers, actual _request-created cleanup task, native originals and real empty citation manager.
- No optional ownership, fake positive permits/candidates/outcomes, SQL revision refresh, bypass fallback, test-task rescue, cause acknowledgement or terminal cleanup success.
- Both native transaction exit_complete and terminal_release_complete must be true before accepting a terminal outcome. Unknown outcomes and acknowledgement failures retain the same actual owner/original.
- No schema, signing policy, consent timing, identity selection, household API, dependency or container constructor change.
- Historical, consent, receipt/terminal completion, startup, API/UI, identity/privacy and real home/elapsed acceptance remain required parts of full Phase 1.
- The appended source preparations are adopted as complete code inputs for THIS task. Their historical “source-only/not released” wording describes authoring, not a continuing implementation hold after this plan's release.
- Scope is not reduced to passing the seven initial failures. Integrate all supplied tests and code; preserve deeper assertions. Do not claim full-spec acceptance until the remaining terminal-preservation and missing-candidate proof gaps have been closed and root review is clean.

## Task 1: Integrate current owned cleanup and exercise its real native paths

### Files and interfaces

Modify production:
- apps/core/src/tuntun_core/services/search/status_writes.py — closed proof types, separate attempt, facet/owner gates, release acknowledgement and pending retention.
- apps/core/src/tuntun_core/services/search/operation_handoff.py — owned route port, wrappers, both actual cleanup sites, ordinary/route pending finish barrier and fallback retention.
- apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py — exact current capture, reobservation, checked atomic removal and preservation.
- apps/core/src/tuntun_core/services/search/route_authorization.py — same-original shell, exact marker proof and whole-set unowned guard.
- apps/core/src/tuntun_core/services/search/workflow.py — mandatory owned lifecycle and repository ports.

Modify exact test/fixture files from appendices:
- tests/fixtures/search_status_owned.py
- tests/integration/search/test_search_route_persistence.py
- tests/integration/search/test_search_owned_route_entry_faults.py
- tests/integration/search/test_search_status_workflow_shell.py
- tests/integration/search/test_search_status_mutations.py
- tests/integration/search/test_controlled_search_workflow_composition.py
- tests/integration/search/test_search_operation_handoff.py
- tests/integration/search/test_search_status_bridge_transactions.py
- tests/unit/search/test_status_writes.py
- tests/integration/api/test_guest_bootstrap.py (only the supplied existing-composition identity assertions)

Create:
- tests/integration/search/test_search_owned_route_capture_authority.py
- tests/integration/search/test_search_owned_route_delivery.py
- tests/integration/search/test_search_owned_route_empty_released.py

Consumes: already accepted native release observer and shared readonly financial proof. Neither prerequisite is to be reimplemented.
Produces: close_owned_turn(*, handoff, record, cleanup, reason), capture_route_removal_in_uow(db, *, preparation)->None and remove_route_source_in_uow(db, *, ownership)->None, with the exact bridge APIs/types in the appendices.

### Ordered steps

- [ ] Save exact before-images and SHA256 for every existing changed source/test file in .superpowers/sdd/search-owned-route-integration-before/ (preserve paths), and a manifest noting new files absent.
- [ ] Install the SQL/guard, capture, delivery and empty/released tests below, plus the four constructor-negative cases from the interface appendix. Do not migrate production or positive-only fixture interfaces yet.
- [ ] Run the five-module RED command below. Initial expected count is 66 failing behavior executions and four unchanged passes; a different count is not automatically wrong, but every failure must be classified. Fix fixture/import/observer mistakes to reach behavioral RED without weakening assertions. The already accepted seven missing-method failures need no redesign.
- [ ] Apply the complete bridge, repository, shell and interface code appendices as one coordinated integration. Shared type aliases are defined once in status_writes.py, matching literally; _RouteCanonical and _RouteTarget use the repository names. Retain current strict receipt and accounting proof.
- [ ] Apply the exact fixture/observer migrations and the persistence double's six-field marker branches, preserving its four-field receipt branch. Strict/unavailable doubles remain strict; order-only doubles cannot fabricate durable cleanup proof.
- [ ] Run the same focused command GREEN, diagnose actual failures systematically, and fix only the scoped implementation or demonstrated test-construction mistakes. Record each material deviation from code inputs and its evidence.
- [ ] Run the native, bridge and consumer regression command below. Record unchanged Gate B/D failures as incomplete project work, not a passing suite; compare against exact baseline evidence where needed. Do not disable, xfail, remove or manufacture success in those tests.
- [ ] Run Ruff lint/format and mypy on exact changed production/test paths. Formatting is allowed; no environment changes.
- [ ] Self-review the before-relative changes, preserve full before-relative diff and a report at .superpowers/sdd/search-owned-route-integration-task-1-report.md. Report terminal handles, exact commands/counts/warnings/durations and final SHA256. Hand all source/runtime ownership back explicitly.
- [ ] Root independent task review and fresh verification follow. No commit is authorized.

### Exact focused command

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

### Exact native and consumer regression command

```sh
.venv/bin/pytest -q tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_async_transactions.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_unsent_budget_proof.py tests/integration/search/test_search_status_workflow_shell.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_controlled_search_workflow_composition.py tests/integration/search/test_search_operation_handoff.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_path.py tests/integration/api/test_guest_bootstrap.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

Use a narrower named file/node while iterating. Every live session is polled by its exact returned handle until terminal. Never kill/restart based on silence or a timeout.

### Static commands

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/status_writes.py apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/search/workflow.py
```

Additionally run Ruff check and format --check with the exact changed test/fixture paths above.


## Review checkpoint clarification

The final scope includes two new supplemental files: tests/integration/search/test_search_owned_route_candidate_gap.py and tests/integration/search/test_search_owned_route_preservation.py. Both are in the twenty-file frozen manifest. All concrete deviations and RED/GREEN history are in the implementation report. The four preservation cases were added after implementation began; no RED is claimed for them. Full Phase 1 and broader cleanup-completion requirements remain open. This review is one task split into two read-only partitions, not final branch or release approval. No runtime commands or file edits by reviewers; root owns fresh verification after explicit implementation handback.

# Complete adopted design

# Owned ordinary search route removal

2026-09-23. Adopted small internal repair under the user's delegated design
authority. This fixes the actual live cleanup path; it changes no persistent
schema, signing policy, consent timing, identity selection or household API.
Implementation is not released by this spec alone. Full Phase 1 remains the goal.

## Evidence and choice

Current native persistence baseline fe7d9b/session53444/3d0cc5: two failures,
five passes, one inherited warning, 4.03s. Both genuine signed route cases delete
the source but leave one status index where zero is required. Handoff `_clean`
also discards its actual ownership at both route close sites, can retry after an
early close failure, and can erase cleanup ownership with an unresolved original.

Considered: let the generic turn-ID deletion update status (cannot establish the
live slot's captured revision/owner); replace the whole lifecycle system now
(unnecessarily joins historical, consent and terminal-completion policy); add an
exact zero-or-one-current-route operation to the existing cleanup owner (chosen).
This coherent repair includes authority, atomic SQL, native cancellation/entry/
exit, acknowledgement, bypass rejection and the actual workflow callers.

Native full-release observation and the shared read-only unsent accounting proof
are accepted prerequisites, not work to repeat. Their root verification reports
are `search-original-release-root-verification.md` and
`search-unsent-budget-proof-root-verification.md` under `.superpowers/sdd/`.

## Scope and ownership

Add mandatory `SearchRouteTurnLifecycle.close_owned_turn(*, handoff, record,
cleanup, reason)`. First require the actual handoff cleanup owner and
`handoff.routes is self`. Use exclusively that handoff's existing native factory,
repository and bridge. Do not add independent constructor dependencies, compare
observing factory callables for identity, retain invocation state on the shared
lifecycle, accept optional ownership, or create a replacement bound service.

Split route and citation ports. Both live `_clean` sites call the owned route
method; citations retain their existing turn/reason interface. Keep unowned
`_direct` separate; turn IDs do not acquire live or historical write authority.
Workflow constructor validation and exact composition tests require the owned
method, and repository ports require capture/removal methods. Use TYPE_CHECKING
owner imports where needed to avoid reciprocal runtime imports.

## Private retained attempt

Add one separate route-removal attempt to the status slot, mutually exclusive
with its ordinary attempt. It retains an opaque identity-only preparation token,
exact original cleanup-task identity, settlement Future, original admitted start
and acknowledged cursor, exact original UoW, observed real transaction ID,
entry-settled/bound flags, capture-started/stored/sealed flags, complete primitive
capture, classification, optional immutable lifecycle mutation permit, claim and
required candidate. A bounded last token/disposition enables exact duplicate ack;
it is not a history and retains no task/original/capture after resolution.

Prepare only on the actual closed, nonretired, nonfinishing slot after prior
original settlement. Capture the acknowledged cursor, never a refreshed SQL
revision. A missing cursor permits only proof of this admission's empty target
set. Note the exact factory-returned original before awaiting entry; ignore entry
return aliases. Native property reads and SQL stay outside the bridge lock.

Successful bind pins the active original's real ID and sets entry-settled/bound.
Exceptional entry, or failed binding before a successful bind, settles entry
without binding and observes any actual ID without granting worker permission.
Once settled unbound it cannot later bind. Never convert an observed ID back to
no transaction. Read, claim and candidate gates all require successful binding.

Factory failure can abandon only the same unnoted preparation. Once returned,
the original remains owned through entry, callback, commit, exit and same-task
`aclose` recovery. No replacement original or foreign-task recovery is allowed.
The separate native `terminal_release_complete` observation is required; it is
not itself commit/rollback evidence or write authority.

## Retained capture and sealing

Repository `capture_route_removal_in_uow` uses its own worker facet to authenticate
the exact preparation and bound transaction before reading, including empty
results. A different bridge's repository therefore rejects before any write.
The read gate marks capture started once. The worker validates and retains the
entire checked immutable primitive tuple capture before returning only `None`.
Repeated capture rejects, even if equal. There is no caller-supplied descriptor,
new bytes-envelope codec or returned envelope identity used as provenance.

Closed tuple structure and all leaves are exact, bounded builtins; convert UUIDs
to bytes and times to validated storage strings. Keep no SQL rows/mappings,
models, closures, worker UoWs or mutable objects in the capture. Validation occurs
outside the bridge lock. Only validated closed values are compared inside it.

The loop seals using only the exact preparation token. It verifies same owner,
original, active outcome, unchanged admission/cursor and stored capture. Unsent
and preserved targets obtain an immutable lifecycle permit with the exact fence;
checked empty is explicitly sealed with **no fabricated mutation permit**.
Sealing never mutates an already-frozen permit. Cause fields remain None: resource
removal neither acknowledges nor authorizes terminal cleanup causes.

Before its first write the repository reopens the complete target set and all
proof, creates a local observed capture, and asks its facet to claim against the
retained capture by exact deep equality and identity checks under the lock. Claim
precedes financial, consume, source, status and outbox mutations. No SQL or native
accessor executes under that lock. Lost read-result delivery cannot seal, claim,
refresh or replay an attempt.

## Source proof and classification

Require complete coverage. Exhaustively scan canonical route sources and indexed
targets for the exact admitted turn; reject malformed, missing, extra, legacy or
other-operation targets. The ordinary specialization accepts zero or one target,
not a hidden historical batch. Verify household pointer/watermark, current/index
mirror, exact captured operation key/revision/admission/session, canonical source
bytes and strict accounting/receipt/state proof. SQL's latest revision never
replaces the captured revision. The canonical route contract has no revision;
compare its exact persisted UTF-8 bytes, not a reserialization.
Nonterminal current session equals the admitted session. An authentic preserved
answered/rejected current instead has the required null terminal session; its
retained route still binds the original admitted session. Do not reject genuine
receipt preservation by requiring that null field to equal the original UUID.

Unsent means the shared real proof establishes unconsumed not-claimed, consumed
claim-begun, or already released/finished with the corresponding authentic marker
and call evidence. Sent/settled is a distinct preservation branch only after full
strict proof. Validation=true continues to require settled successful accounting;
the phase name alone cannot make such a route unsent. Missing an expected route
or index is corruption, not checked empty.

Checked empty with a cursor requires no expected route/receipt and a fully proved
empty target set for that same cursor. With no acknowledged cursor, prove absence
for the admitted operation and turn; an unrelated preceding completed current
must not be borrowed as this admission's cursor or starting revision.

## Atomic writer

For a proved unsent target, use the existing genuine release helper (which again
validates proof) and exact affected-row checks. Close only the captured begun call
and release its reservation. Delete a consumed marker by its exact captured
id/operation/scope/idempotency-key/state/expiry; never broadly delete markers for
an unconsumed source. Delete canonical source by exact key and BLOB byte equality.
Delete index by exact household, route, operation, sequence, captured revision,
ordering, turn, reservation, issue time, phase, validation and null receipt.

CAS the surviving current once: same household/operation/sequence/revision,
admission/session, phase/validation, source pointers, cleanup=0, stored timestamps
and null receipt/audit; set route NULL, phase closing, revision r+1 and transition
time. Preserve reservation, validation, admission/session, household pointer,
watermark and pending cleanup. Do not run strict mirror proof in the temporary
middle state between deletes and current CAS. Reopen it after consistency.

Record an immutable surviving-cursor candidate before worker return. Same key,
r+1, closing, unchanged validation, cleanup false, no route/receipt/audit, and real
reopened reservation/call/cost IDs are required. A legitimate consumed route may
add its real call ID even when the earlier acknowledged cursor predates consume;
do not require stale accounting IDs to remain empty. No removed-operation effect,
terminal source, cause acknowledgement or slot retirement is produced.

Preserved sent/settled keeps source/index/current/finance unchanged and records a
distinct verified preservation candidate. Both nonempty branches enqueue the
genuine reconciliation outbox in this same original: actual route ID for removed
unsent, empty revoked IDs for preservation. Subject and IDs come only from checked
retained proof. Checked empty writes nothing and deliberately rolls back.

Any failed predicate or outbox failure rolls the entire transaction back. Old
generic destructive-helper callers must whole-set preflight before their first
financial mutation and reject an unprepared indexed/current-linked removable
target. Complete coverage plus a missing index is corruption, not permission for
legacy fallback. Earlier writes in the calling transaction must also roll back.
This guard is not a substitute for the still-required authentic historical and
consent removal workflows.

## Exit, acknowledgement and failure retention

The same actual cleanup task fully exits/recovers its exact original and then
acknowledges it. Preserve the first exception object; cleanup/ack failures add
content-free secondary notes. Never infer outcome from an exception or delivery.

| Observed exact original | Result |
| --- | --- |
| Settled unbound entry, no ID ever observed, outcome None, native release exactly True | No transaction; no rollback or cleanup-success claim. |
| Settled unbound entry, genuine not_started, matching ID, outcome exit complete and native release true | Never started; not rolled back. |
| Genuine rolled_back, matching ID and both complete indicators | Clear attempt; checked-empty only if the exact bound empty capture was sealed. No cursor change. |
| Genuine committed, matching ID and both complete indicators | Require bound/sealed/claimed and its retained candidate; install one unsent cursor or preserve the unchanged sent cursor. |
| Unknown, incomplete, mismatch, committed without required candidate, unexpected failed-entry commit | Retain original and attempt, remain fenced and unresolved. |

Known committed cancellation installs the retained candidate only after full
release, then propagates the original cancellation. Ack releases bounded retained
references outside the lock and never changes causes, acknowledged generations,
applied scopes, cleanup_complete, finish proof or retirement. Late close causes
remain recorded and pending; they do not revoke this cause-neutral removal.

After failed recovery, publish a done settlement signal while retaining unresolved
state so observers report pending recovery instead of hanging. A done signal is
not proof of successful exit. Native recovery is attempted before the original
task returns; no new cross-task recovery service is invented.

Every ordinary issuance/retry/claim, suspend publication, finish and retirement
gate must account for this separate attempt. Pending lookup includes noted but
unbound entry. `finish` must check pending state before its one-shot flag, lease
release or record cleanup; it must not erase the original owner. Early owned
close failure sets drained=false and cannot retry through the later scope loop.
Fallback ownership is retained while its exact original is unresolved.
The finish guard covers retained ordinary originals too: failure while draining
the preceding body transaction must not let finally erase that recovery owner.

## Verification and delivery boundary

Use actual migrated SQLCipher, real signed start/reserve/route producers, actual
`_request`-created cleanup task, native originals and real empty citation manager.
Migrate both failing persistence cases and the sent case without dropping existing
finance/marker/outbox assertions. Prove r3→r4, preserved admission/session/validation/
reservation/watermark and strict post-write selection. At immediate owned-method
return, cause acknowledgement/scopes remain unchanged. Outer cleanup still reports
pending recovery because terminal/completion Gate B is not implemented here.

Add genuine empty/rolled-back-start, wrong-owner/bridge/token/original, duplicate
capture/claim, stale/extra/missing source, SQL-trigger rollback at every destructive
stage, late cause, result loss, commit cancellation, failed/partial entry, incomplete
close/source release, unknown commit, missing candidate and acknowledgement failure
cases. Recovery must execute in the actual original cleanup task, never fixture
teardown. Prove old helper cannot partially mutate a mixed selected set before
rejecting an indexed target. Existing body/receipt/finish regressions stay intact.

Implementation scope: status_writes.py, operation_handoff.py,
search_status_repository.py, route_authorization.py, workflow.py; exact affected
test fixtures and tests identified in the implementation plan. No production
container constructor change is needed. No schema/dependency/Git/network/install/
credential/native-capture/provider/Reachy/VPN operation is authorized. Historical,
consent, receipt/terminal completion, startup, API/UI, identity/privacy and real
home/elapsed acceptance remain required parts of full Phase 1.

