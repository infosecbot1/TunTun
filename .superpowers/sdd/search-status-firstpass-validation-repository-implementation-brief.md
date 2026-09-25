# Increment B1 — real first-pass / validation repository transitions

2026-09-23. This brief is prepared but HELD until root sends an explicit release.
It slices the already-adopted B work into repository then actual workflow shells;
it does not reduce B, C, D or Phase1 acceptance. No runtime follows from reading it.

## Exact requirements and controlling reads

Read this first, then these bounded controlling sections under .superpowers/sdd:
- search-status-workflow-validation-root-adjudication.md (full).
- search-status-workflow-validation-preparation-report.md sections3,5–7.
- search-status-source-writer-interface-report.md section4.
- search-status-task3-repository-blueprint.md sections4,6,10.3.
- search-status-firstpass-validation-preparation-report.md (full) and the root
  held-source handback. These describe the actual drafted test recipes and gaps.

Implement only transition_in_uow's adopted first_pass_entered,
validation_entered and active_phase_refresh support for first_pass/validating,
with any tightly necessary private repository helper changes. Keep the exact
public method signatures. Existing starting/decision/reservation/route behavior
and ownership semantics must remain unchanged.

Exact same-task admitted body, retained key/revision and genuine worker claim
are mandatory. Claim precedes writes. Complete coverage, exact current pointer,
key, original admission, current/index copies, cleanup=false, real source proof
and trusted time are prerequisites, not caller declarations. One original UoW,
no nested transaction, commit, publication, provider call or observer repair.

Closed event relation (all absent combinations reject):
- first_pass_entered: reserved -> first_pass; v=false. Exact already-bound
  reservation/route, allowed reservation, no receipt. It accepts actual authorizer
  consumption/claim_begun before dispatch; do not incorrectly demand no call row.
  The status permit retains only reservation/route at this point. Actual plan and
  adapter authorization ordering remains the separately required B2 workflow gate.
- validation_entered: first_pass -> validating; v becomes true. Reopen genuine
  canonical route and finished, succeeded, settled accounting with actual call,
  ledger and settlement time; exact receipt absence. All four reservation, route,
  call and ledger IDs equal retained permit sources. Receipt/audit IDs are absent.
- active_phase_refresh: same starting/deciding/reserved/first_pass/validating
  phase only, preserving exact validation bit and phase-appropriate source tuple.
  Enforce the same authentic phase predicates; no terminal or closing refresh.

CAS current once using captured household/operation/sequence/revision and advance
r->r+1. Mirror exact phase/v/revision to the bound new-route index in this same
original, with old key/revision/source predicates and actual rowcount1. Any zero
row/index/source failure rolls back both. Preserve all admission/source fields
and monotonic validation bit. Record the candidate only after valid mutation,
with exact resulting phase/v/full sources; _record_active_candidate currently
hardcodes false and must not erase validation. No SQL-selected newer revision.
Real full-exit acknowledgment alone advances the loop cursor; repository does
not do so. Real rollback retry keeps same token/tuple/key/revision, revalidates
all sources, and is never automatic.

Do not change accounting/receipt/source-verifier policy, bridge ownership,
installer, schema, source allocation, lifecycle, terminal/cleanup or API behavior.
If actual code reveals a required change outside this scope, provide the precise
source dependency to root; do not substitute a fake positive or broaden ownership.

## Ownership at explicit release

Own exactly these two source files (capture dirty-before bytes/hashes first):
1. apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
   baseline9d94854de1fc0d512b0cf517937441ef1c92213b23af35e8c077f8b01451bf42.
2. tests/integration/search/test_search_status_validation_transitions.py
   baselinee441d9c1bede5a6b0514b7afccbf8d76ad329968163b168c3cab77aece0e2bf7.

At release the 49-case/10-function draft becomes yours and is explicitly
activated for focused collection/runtime. No other held drafts become runnable.
Root already read its full source/provenance and corrected secondary-note
preservation, but it has never run: inspect any failure before classifying it.
Fixtures/imported helper sources must be read, not edited. Tests retain genuine
same-task owner, native original, producer-created reservation/route/consume and
financial settlement; no seeded positive current/index/terminal/receipt/call/
ledger or fabricated outcome/cleanup proof. SQL corruption and actual SQLite
fault triggers remain explicit negatives only. No skip, xfail or success inferred
from lifetime-only fixture teardown. Additional bounded tests belong in this
same file if needed to demonstrate the exact required relation.

Sole Python/SQL/test/static ownership transfers only in root's explicit release.
All commands use this existing worktree and .venv; no detached runs/children.
Before every launch ensure prior own handle is terminal; report exact live
handle immediately. Poll exact handles, never discover/kill/restart on silence.

## Verification and final artifact contract

Use TDD: execute the activated draft before implementation, explain observed
failures (missing support versus fixture defect), implement, then repeat all
49 cases on the final bytes. Do not describe an unrun draft as RED evidence.
Required final related regression files, serial and explicit (not broad discovery):
- tests/unit/search/test_status_writes.py
- tests/integration/search/test_search_status_bridge_transactions.py
- tests/integration/search/test_search_status_mutations.py
- tests/integration/search/test_search_status_budget_writes.py
- tests/integration/search/test_search_status_budget_shell.py
- tests/integration/search/test_search_status_route_writes.py
- tests/integration/search/test_search_status_route_shell.py
- tests/integration/search/test_search_status_route_policy.py
- tests/integration/search/test_search_status_start_replay.py
- tests/integration/search/test_search_status_workflow_shell.py

Root3f33a2 confirmed all ten exact filenames above exist. Keep these explicit
paths; do not replace this bounded list with broad test discovery.
Existing two unsent-route lifecycle failures are genuine open D obligations;
report them unchanged, not expected/waived/green. If _prove/_state/selection or
shared verifier semantics change, first ask root for expanded full persistence
gate (including actual 257-item cases); ordinary transition support must not
quietly bypass that risk decision. No full privacy/identity/Reachy modules.

Run Ruff check/format-check both touched sources. Use source-aware mypy on the
repository with MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src
and --follow-imports=silent; include affected declared private types if required.
No installing tools, uv run or dependency changes.

Write search-status-firstpass-validation-repository-implementation-report.md
with actual commands, terminal handles, exact counts/errors, TDD sequence,
unresolved findings and separate B2/C/D obligations. Capture full-context
dirty-before-to-final patch and SHA256 before/final manifest for the two files;
independently verify hashes and artifact correspondence. Freeze source and
explicitly return all source/runtime only after every handle is terminal.
Root performs independent review/fresh risk-proportionate verification. This
bounded result cannot claim full B, passing workflow cleanup or Phase1 delivery.

Standing holds: no Git writes/stage/commit/merge/push/PR/cleanup/newworktree;
no install/download/sync/uv run/network/browser/listener/SSH/VPN/Reachy/native
capture/installedDB/Keychain/realcredentials/process discovery/PID kill.
Private synthetic SQLCipher and existing native privacy fixtures only.
Preserve all unrelated dirty work. apply_patch for authored edits; disclosed
mechanical formatting is permitted. No major policy/design change is authorized.
