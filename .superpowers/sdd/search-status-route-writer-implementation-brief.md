# Real route writer — next implementation brief (NOT RELEASED)

2026-09-23. Prepared while the budget writer owns runtime. Do not implement,
import or collect future route tests until root accepts the budget/bridge and
explicitly releases this group with fresh exact before hashes. This is an
internal implementation increment, not full workflow or Phase1 acceptance.

## Controlling sources and design

Read the complete route retry root adjudication f13d216f and preparation report
96cae518, source-writer interface report sections1/3/4/5 and its root adjudication,
and blueprint sections4/6/10. Preserve accepted original transaction mechanics,
current budget prepared-input semantics and actual same-task ownership. Current
budget/native-note corrections, if any, must be accepted before this release.

Adopted design is the existing-slot sealed canonical route plus bounded adapter
continuation BEFORE abandonment. No automatic/public retry, second owner, generic
transaction broker, durable replay archive, schema or policy expansion. Same
deciding body and same authentic token, not a new public decide invocation.

Root source review reconfirmed actual gaps at mode_policy.py's unconditional
ordinary-exception release, container.py's unbound adapter transaction, the equal
source early return in route_authorization.py, and missing actual owner forwarding
in workflow.py. Current production composition is already incomplete; do not
invent an optional compatibility path or a per-test bridge to call it ready.

## Ownership and immutable baseline

Use only the existing worktree. Capture exact before-images/hashes/full-context
delta before editing; extensive unrelated dirty work belongs to the user.
Production scope is these seven files, route-related changes only:

- services/search/status_writes.py and operation_handoff.py;
- services/search/route_authorization.py and mode_policy.py;
- services/search/workflow.py (mandatory forwarding/port alignment only);
- adapters/sqlcipher/search_status_repository.py;
- bootstrap/container.py (existing route adapter only; actual production wiring
  requires the already planned shared bridge and is not replaced with a new one).

Preserve budget, receipt/two_pass, native UoW, public DTO/schema and lifecycle
behavior outside this scope. Shared owned test helpers may be factored only if
necessary without changing genuine setup or the budget's stable re-exports.
Core draft test_search_status_route_writes.py and shell draft
test_search_status_route_shell.py remain root-owned until a separate exact-hash
handoff. Both are UNEXECUTED: core52 and shell40 source-counted cases. Remove
their temporary __test__=False before TDD; otherwise a zero-test pass is not
evidence. No import/collection before release. Additional policy integration
tests are allowed in disjoint named files after declaring their paths.

All Git/install/download/sync/network/listener/SSH/VPN/Reachy/installed DB/Keychain/
credential/cleanup and major-policy holds persist. Existing .venv and private
synthetic SQLCipher only; one explicitly released Python/SQL owner; Node idle.
Preserve and poll exact live handles, never restart from silence/timeout.

## Sealed route issuance and continuation

Implement the exact adopted status_route and _status_route_attempt APIs. Add only
_route_input: bytes|None to the existing immutable permit, nonempty exact bytes
ONLY for bind_route, bounded by the existing65536 canonical parser limit. Validate
primitive type/length before slot lock; no parsing/financial/user code under it.
Reservation input rules remain unchanged. Generic bind_route issuance rejects.

Issuance requires actual current DECIDING/no-plan/not-closing body and reserved,
reservation-only cursor. Capture full canonical route bytes once. Match the
reservation/route IDs and admission tuple; do not obtain authority from SQL.
Lookup returns only latest genuine rolled_back/committed acknowledgment of that
same route permit. Rollback requires captured r/reservation-only; commit requires
r+1/exact route+reservation. Wrong task/record, copy, plan publication, answering,
close, retirement, supersession, pending/incomplete/unclaimed/unknown all reject.

Adapter persist_issued requires handoff, record and ownership. Required status
and status_repository constructor keywords use the actual owner's same facet and
repository; no defaults/nullability. Require full canonical input/event/IDs/key/r
before opening original UoW and independently in the source callback before INSERT.

_resume_issued accepts only handoff/record, decodes sealed input and selects real
same-token rollback retry OR pure committed read. Never accept replacement route,
reprepare policy/budget/IDs/time/consent, create a new permit, or swallow cancellation.
Live insertion constraints still apply to unchanged input, including expiry and
genuinely abandoned/released accounting. An old input is not an expiry waiver.

## Atomic source, index and current status

Extract genuine synchronous _require_issued_route_source_in_uow and
_insert_issued_route_source_in_uow from the existing source implementation. Use
existing canonical encoding/parser and genuine budget tuple checks, not a copied
fixture writer. Source insert requires rowcount1 and rejects ANY existing source,
even byte-identical. No first-write adoption/backfill or INSERT OR IGNORE.

Keep SqlSearchRouteAuthorizations.persist_issued_in_uow async with mandatory
key, expected_revision, ownership, status and status_repository keywords. Its ONE
sync callback claims the actual permit before ANY source/index mutation, compares
sealed input, inserts source, then calls bind_route_in_uow. Inner bind uses
require_claim (not another claim), validates full coverage/current/captured
key/r/admission, actual canonical source and authentic budget accounting, and
performs index insert + current CAS + candidate capture atomically. The exact
new state is reserved, validation=false, cleanup=false, route+reservation, r+1.
Current/index copies must agree. Reject malformed, missing, conflicting or
preexisting links; any failure rolls back source, index and current together.

Carry blueprint10.3's existing active_phase_refresh relation through this newly
route-bound reserved state: retain exact phase/v/source pointers, reverify the
canonical route/accounting and current/index agreement, CAS both copies to the
same next revision, and record that actual candidate in the original transaction.
The core draft's post-read/supersession cases depend on this genuine transition.
Preserve existing reservation-only refresh; do not open first_pass, validation,
receipt, closing or terminal events as an incidental compatibility fix here.

Use the existing repository trusted clock for current write-time checks, not a
caller-provided now override or a new clock authority. Verify route issuance
relative to genuine admission and source times, future time rejection, live route
expiry and budget eligibility. Historical committed verification must NOT impose
new live expiry/consent/repricing conditions on a previously committed result.

## Original transaction shell and pure committed read

Existing adapter factory creates the actual original UoW on the same loop task:
enter -> bind exact original -> callback -> commit -> complete exit -> ack. Only
known committed AND complete exit can deliver success/cursor. Preserve primary
failure/cancellation if exit/ack fails, with safe opaque secondary notes. Keep
__aexit__ conditional on successful entry, but inspect original outcome and try
same-original aclose after incomplete entry too: native __aenter__ can raise after
real BEGIN and unsuccessful cleanup while retaining its writer lock. Recovery
must not be nested under the successful-entry flag. Acknowledge only an actually
bound original; partial entry/bind failure grants no rollback/retry authority.
Unknown and incomplete exit remain fenced. Recovery is same object's aclose in
the same original task only. No cleanup-task/new-UoW outcome reconstruction.

_read_committed_issued verifies actual same retained committed permit BEFORE a
single read UoW. Reopen exact canonical route, compare ALL sealed bytes, and invoke
verify_bound_route_in_uow at captured key/r+1 with route/reservation/issued_at in
that same read callback. Fully exit, then repeat the exact committed lookup and
identity/cursor comparison before result delivery. handoff.check alone is not
enough. No claim/bind/ack/retry/commit/source write/index repair. Missing/changed/
removed source or index fails without restoration. Preserve primary read/exit
errors and original write acknowledgment; later legitimate read remains possible.
The read wrapper has the same incomplete-entry recovery obligation, without any
write acknowledgment or ownership binding for that read original.

## Actual policy forwarding and abandonment

Require handoff/record on WebModePolicy.decide and forward actual values from
workflow._decide, through budget reserve and _persist_route. Type budget port
return as BudgetReservation; no UUID/duck-object compatibility fallback. Build
route once only after a genuine allowed reservation with matching request/attempt.
Seal via actual status_route immediately before writer await; required route port
signatures match the adapter. Do not retain owners on shared services/callbacks.

Capture route_issued_at ONCE using existing trusted _decision_time() AFTER the
genuine allowed reservation has been acknowledged and its result/binding checked,
immediately before route construction. Set issued_at to that value and expires_at
to route_issued_at + timedelta(seconds=30). Do not reuse the policy-entry time:
real accounting requires reservation.created_at <= route.issued_at <= verifier now.
Preserve the earlier consent/provider/citation decision snapshot; no re-review or
repricing. Sealed continuation retains these exact original issuance/expiry bytes,
never samples replacement route timestamps. Add actual policy+budget+adapter
integration with clock advancement between policy entry and reservation creation,
successful first bind, and unchanged issuance/expiry through genuine same-token
rollback continuation. Retain source-time inversion/future-time/expiry rejection.

Budget denial is a real denied reservation, not malformed allowed pricing: stop
before route construction/issuance or allowed-reservation release. Use existing
SearchDenied with bounded reason search_budget_denied; existing outer fail-closed
handling remains. This provides no GateB decision-audit receipt or permission to
finalize no_web without its separately required evidence. Malformed/substituted
budget results fail closed; do not release an arbitrary ID from an invalid result.

On ordinary route persistence failure, preserve the original error. Only actual
_status_route_attempt proving this exact permit's completed rollback and active
deciding owner may select existing genuine proven-unsent budget release as
ABANDONMENT. That financial release independently verifies source proof. No release
on committed/unknown/unclaimed/incomplete/closed ownership merely from exception
type. Failed lookup means no release, not a replacement primary exception. If
release itself fails, keep primary and add only an opaque secondary note.
Cancellation propagates into existing owned-close behavior unchanged. Public
workflow failure still closes; do not promise retry after that boundary. Genuine
release may coexist with reserved projection but must block future route INSERT.

## Tests, honest caller migration and acceptance

Obtain real RED/GREEN, distinguishing missing prerequisites and fixture errors.
Use the prepared core matrix plus genuine original-shell tests covering worker
cancellation, lost callback/commit delivery, primary+secondary failure, preclaim
failure, ambiguous commit, incomplete exit, claim/close order, and post-read owner
fences. Both write and committed-read wrappers need genuine post-BEGIN entry
failure plus one-shot native cleanup failure cases: same original/task recovery
must finish before the primary reaches the caller, with no manufactured claim,
ack or retry. Restore hooks and drain exact originals in assertion-failure teardown.
Actual barriers/tasks finally drain; timeout is not terminal proof.
Real policy+adapter tests must prove outcome-specific abandonment and preservation
of primary errors, not synthetic committed flags or SQL-shaped fake Db outcomes.

Migrate affected existing status unit/handoff/bridge tests without weakening
ownership assertions. Existing pure policy tests can isolate decisions but cannot
prove real source/transaction outcomes. Keep their eligibility/review/cap/commitment
assertions and add denied-result cases. Existing fake route persistence tests must
be supplemented/replaced with genuine scratch original/source/status evidence.

In the named migration0022 persistence fixture ONLY, call the same extracted route
source kernel inside its actual original UoW before genuine consume/commit. Do not
mint fake status owners or create post-barrier records there. Preserve existing
real mark_sent, provider attestation, settlement and receipt recipes.

Inventory all direct source/adapter/policy callers with required signatures and
separate migrated tests from deferred full workflow/bootstrap/data-lifecycle/
receipt integration. Do not make any optional bypass to turn those suites green.
Full production composition must eventually inject one process bridge and its
same facet/repository to the actual handoff and all writers; this route increment
cannot claim it before genuine start/lifecycle/receipt wiring is implemented.

Required gates: full core route draft, added shell/policy integration, existing
route/policy tests after migration, modified status/handoff/bridge/outcome tests,
accepted current budget writes/shell and both budget directories, mutation tests,
and full persistence62 INCLUDING both257 paging cases. Record actual remaining
caller failures separately. Scoped Ruff/format and source-aware mypy on all seven
production files; serial runtime. No skips/xfails or historical full-search pass
as a substitute. Before final acceptance, independent focused spec/quality review,
exact frozen full-context patch/hashes/report, terminal runtime handback and fresh
root verification are mandatory. Full objective and all later gates remain active.

Root source review of the shell draft is recorded in
search-status-route-shell-preparation-root-review.md. Its40 cases include both
worker-claim/close orderings, which are absent from core52. Neither draft proves
actual retirement/full lifecycle; those remain mandatory later integration gates.

## Independent brief review resolution

Review07a13dac (full root-readd94aaf) found C0/I1/M0: old policy-entry timestamp
predates real reservation creation. Root independently confirmed actual accounting
constraint3d2441 and adopted the explicit post-reservation capture/test above.
No accounting verifier weakening or new retry/policy is authorized. The review
found no other material contradiction. This remains a SOURCE-ONLY unreleased
implementation brief; neither review nor correction proves working route code.

Budget implementation review66929cd5, independently confirmed by root e59a41,
also exposed a concrete partial-entry recovery gap. The shell/test wording above
explicitly carries that same-original recovery obligation into both route wrappers;
no new UoW mechanics, transaction authority or cleanup owner is introduced.
