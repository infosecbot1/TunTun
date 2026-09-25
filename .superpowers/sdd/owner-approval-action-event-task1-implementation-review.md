# Action-event Task 1 — independent implementation review

## Scope and evidence

Reviewed the complete Task 1 requirements and both controlling corrections:

- `owner-approval-action-event-implementation-brief.md`
- `owner-approval-action-event-root-adjudication-v2.md`
- `owner-approval-action-event-task1-initial-state-adjudication.md`
- the prior initial-state design review, test authoring note/review, semantic
  service report/review, and final Task 1 report
- all five current production/test paths, including the complete storage module
  and the beforecopy-relative port/repository/storage deltas

Final reviewed hashes match the author report:

| Path | SHA256 |
| --- | --- |
| `apps/core/src/tuntun_core/services/actions/approval_history.py` | `d35dfa22c6aa267e9106f3a1acc9179acaec369e31f178a980bcd0b752692b7f` |
| `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py` | `559b43055c89ca490847981d5d23da25688f36e5519f766f8aa3127b61f6e911` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py` | `6717ada64e6dd5f66886085158e9a856f2333909cec30b4cc7cbcbff9fb70cd4` |
| `tests/unit/actions/test_approval_history.py` | `7f9a915f3c68234eed8fb5841ba0b1a355a66e083d5166dfc001401dab48abb2` |
| `tests/integration/storage/test_owner_approval_event_storage.py` | `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7` |

This was a source-only review. I did not import modules, execute tests, or run
SQL. Root/author verification is treated as reported evidence, not as work rerun
by this reviewer.

## Verdict

- **Spec Compliance: Approved.** No Critical, Important, or Minor specification
  finding remains in this Task 1 slice.
- **Task Quality: Approved.** The implementation is cohesive, fail-closed, and
  covered by meaningful pure and real-storage witnesses. The reported full gate
  is terminal with 481 passing tests and one inherited warning; the sole later
  E501-only literal split was covered by the exact affected test and final scoped
  static checks.

## Findings

None.

## Spec and quality analysis

### Repository interfaces and worker boundary

The event port adds exactly the adopted original-pair sync/async APIs and the one
asynchronous initial-state API; it leaves generic request reads intact
(`approval_evidence_port.py:13-58`). The repository's async pair and initial
methods each make exactly one `run_sync` call returning only a parent/request/raw
event primitive snapshot, then reconstruct and authenticate on the caller side
(`approval_evidence.py:65-92,387-431`). The synchronous pair method remains
available for a caller already inside the worker transaction.

The shared `_checked_events` path first authenticates and source-matches the
owning request, rejects marker 0 with any retained event, opens every decision
and closure with the purpose-separated signer, verifies exact request commitment,
namespace/version/kind, request/event chronology and enrollment rules, rejects
duplicates, and enforces closure-after-decision chronology
(`approval_evidence.py:396-431`). Exact `CommitmentValue` and
`SealedApprovalEvidence` constructors validate the SQL primitive types despite
the static casts. A closure may coexist with the required original decision but
cannot substitute for it; initial state requires both slots absent
(`approval_evidence.py:76-92`).

The existing `require_existing_request_*` methods still use only `_snapshot` and
`_checked` (`approval_evidence.py:248-275`). This deliberately preserves action
and memory staging retry behavior when legitimate events already exist. Existing
put paths now reuse the same event parser without changing first-event,
idempotent retry, or first-closure semantics.

### Semantic service

Preflight and record both use `require_initial_request_in_uow`, while replay alone
uses the authenticated original pair
(`approval_history.py:74-104,138-175`). Thus record rechecks the same caller-owned
UoW state and does not treat preflight as transferable authorization. Canonical
format 0 is the only skip; authentication/storage errors propagate.

The service revalidates exact staged and nested models, preserves unrestricted
positive actor generation, compares the full signed request/binding, reconstructs
the exact auth context, fixes decision/cause/self action ID, and records the
original grant and consumed time. Replay accepts no retry auth or time and checks
the immutable original against the retained workflow. The earlier identity hole
remains closed: `identity.enroll` requires a local receipt plus exact enrollment
ID; all other actions require exactly one claim/receipt with null enrollment
(`approval_history.py:260-272`). No SQL, clock, transaction, current-authority,
policy, provider, or commit responsibility moved into the service.

### Tests and preservation

The strict semantic double distinguishes `initial` from `pair`, checks exact
UoW/key/household, and exposes no permissive fallback. Its cases cover binding
and required-assurance disagreement, forged nested staged/auth models, fixed
event fields, original chronology/grant, format-0 skip, storage failure,
claim/receipt/enrollment shapes, replay semantics, and the corrected external
identity-claim rejection.

The real SQL tests cover both namespaces for canonical format 0, clean format-1
initial state, prior decision, closure-only, malformed decision/closure,
cross-bound request commitment, marker mismatch, missing request, source drift,
and missing decision. They prove one-worker/caller-side opening, read-only SQL,
damaged-state non-repair, transaction rollback restoration, valid coexisting
closure handling, and the required executed-parent positive. The explicit generic
request-read assertions show the initial-state correction did not narrow staging
retry behavior (`test_owner_approval_event_storage.py:997-1071`). The preserved
32,324-byte original prefix hash matches its beforecopy.

## Verification qualification

The final report accurately distinguishes the full 481-test run from the later
style-only SQL literal split and records the exact affected-test rerun. It also
records final Ruff, format, and strict typing passes on current production bytes.
No live Task 1 handle remains. I found no source reason to require a duplicate
reviewer test run.

## Cannot verify / outside this Task 1 acceptance

- Task 2 must still wire the mandatory history dependency and prove preflight
  denial before grant consumption/provider I/O, same-UoW record ordering, and
  replay checks before retry I/O.
- External dispatch/finalization rechecks, actual local identity enrollment-ID
  propagation, actor-generation closure writing, production composition, and
  rollback across those semantic writers remain later tasks.
- These storage reads authenticate evidence and source consistency; they do not
  confer or replace current owner/subject authority.
- This review does not accept the whole action-event increment, Owner Approval
  GET, installed runtime, or Phase 1.
