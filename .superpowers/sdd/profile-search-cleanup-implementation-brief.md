# Exact profile search cleanup — implementation brief (RELEASED)

2026-09-23. Root accepted the accounting prerequisite and explicitly released
this bounded stage as recorded below. Full Phase 1 remains active.

## Root release — 2026-09-23

RELEASED to the explicitly dispatched profile-cleanup implementer. Accounting
root acceptance is 0e34ab0a327c50a0d2b47ab5b60a27fd30934c684bac43c79dd22d7c1da5aeb3;
its 41-path accepted manifest is 489afcbbb2a41458a130538ae038de7768f018c4076f0b250c837d602adafeec.
Root's exact combined test session92351 is terminal: 253 passed/one known warning,
exit0; root Ruff41/coremypy5 passed. The 19 script-inclusive type errors are
separately recorded remaining debt, not a green script-wide gate.

The six production paths listed below and their named test adaptations are now
transferred. The fresh implementer has SOLE Python/SQL runtime after dispatch;
root and other agents are SOURCE-ONLY. Root has no live process. Existing .venv
only and all standing safety/authority holds apply. Preserve each actual dirty
before file with apply_patch and compare bytes/hashes before editing it.

Frozen accounting dependency identities:

- guard.py: 0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5
- reconciler.py: 6b5af4d03205cd6bd875905e9a76f8740c39b59b1b7b14bc2b0d21b59b415cc1
- identity_repositories.py: e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251
- subject_revocation_handlers.py: b2354df57b916958c42a295f0a4f5135ae519dbc303586626253fc26e513bca7
- container.py before this new dependency-only edit:
  a5a5dfc4af5c2dbb2c69d1c6149030f3556f34b0ed5192e9e8794b0562267213
- tests/identity_support.py: 25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97

The prepared transaction module is also transferred:
`tests/integration/data_lifecycle/test_profile_search_transaction.py`,
dcc3c93a6a01d8c6e5b47ff40437c9549cfab8fa4bcc50cc05aa49a57cab3d9a;
preparation report809095acb0e575ed524a6ee264e72bbec52bc27c19532ebe3556e7d6b4c998f8.
Root source-reviewed the same-author correction: local evidence now matches the
guard's receipt keys/clock, and pre-return setup failures close the factory.
Six cases are SOURCE-PREPARED, not passing. Preserve their assertions and report
actual initial failures honestly. They prove direct destruction/pending only;
full service complete/replay, audit preservation and pending-job/archive effects
still require the coverage below, not a substitute claim from these tests.

Clarification: the blueprint sentence 'builder callers need no new argument'
applies only to the composed source-integrity adapter. This brief/preflight's
required explicit budget_guard argument governs the builder and all callers.
Accounting-only obligations in the blueprint are accepted; do not reimplement
them. Mixed profile/guard obligations remain this task. No new user design
approval is needed for these already-resolved internal interfaces.

## Requirements and accepted prerequisites

Implement the remaining profile-destruction and archive requirements in Tasks
2 and 3 of search-settled-cleanup-production-blueprint.md (45b0257b). Ordinary
cleanup is already accepted (4ef74a82); do not redo or weaken it. The accounting
prerequisite supplies the actual same-UoW BudgetGuard settlement/finalizer and
terminal proof; its final acceptance/hash must be recorded before release.
Read those two task sections and their explicit interface gap in full, not the
ordinary task or historical command suggestions.

Required result: profile deletion atomically finalizes authentic accounting
before losing route ownership; removes only exact target route/receipt/consume
records; preserves terminal accounting/audit evidence; and cannot reconcile
backups or become complete with retained target or unassignable search evidence.
Do not reduce this to ordinary close, a fake integrity port, no-op cleanup,
unsent-only coverage or catalog-only archive checks.

## Resolved minor internal composition

Use required keyword budget_guard on SqlProfileDataDestroyer and
build_sqlcipher_lifecycle_external_action_provider. Production passes the exact
configured core.budget_guard already shared with identity and factory facades.
No optional/default, replacement guard or late lookup. Validate that the
dependency belongs to the same factory/clock before work; do not require an
identity cascade in the supported non-cascade destroyer path.

The required source_integrity keyword belongs to ProfileDeletionService.
Compose SqlProfileDeletionSourceIntegrity(existing_factory) there. It opens its
own read-only UoW and explicitly rolls back. The destroyer instead calls the
same synchronous graph validator inside its existing transaction; never invoke
the async adapter under that transaction. The exact call-site map is
profile-search-composition-preflight-report.md (e47cb19e). Preserve its three
scenario guard handoffs and its bare-factory tombstone coverage: create the
existing real build_test_budget_guard(factory, clock, keys) before first UoW,
not a fake/default or needless second registered guard.

Expose the existing canonical receipt key/parser via the approved public
helpers, preserving validation. Separate profile-only destruction from the
accepted ordinary helper. Run provider finalization first, exact destruction
second, shared global graph validation third, all under the same active UoW.
Every active/revoked and cascade/non-cascade branch runs the coordinator once,
before a cascade/generic inventory can remove route ownership. Preserve exact
row-count fences and sorted deleted-route IDs.

A valid receipt must have canonical key/turn and a complete single-subject/
single-household route set; validate receipts independently of markers. Validate
markers independently of receipts, including canonical route/attempt pair,
consumed state, exact expiry and exact bound call. Missing, malformed, mixed or
unassignable sources fail closed using the four approved pending reasons.
Retained target routes block even without a receipt/marker. Well-formed wholly
unrelated graphs remain unchanged and do not block. No expiry purge, historical
ownership inference, tombstone manifest, accounting backfill or migration.

The service integrity call is FIRST in pending reconciliation, before session/
action-result replay, backup deletion, WAL checkpoint, archive adoption/create
or job completion. Upgrade-pending jobs must take this path without rerunning
destruction. An open job still needs authenticated command replay after crash;
do not invent missing persisted command authority.

## Intended production ownership after explicit release

- apps/core/src/tuntun_core/services/search/receipts.py
- apps/core/src/tuntun_core/services/search/route_authorization.py
- apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
- apps/core/src/tuntun_core/services/data_lifecycle/deletion.py
- apps/core/src/tuntun_core/bootstrap/action_memory.py
- apps/core/src/tuntun_core/bootstrap/container.py (required dependency only)

Accounting guard/reconciler/identity finalizer are frozen prerequisites, not
automatic edit scope. Request an exact justified path extension for a concrete
dependency defect. No backup production/index, status migration, audit policy,
async UoW engine, installed state or external authority changes.

## Prepared tests and additional required coverage

Transfer frozen tests only after confirming their current hashes/reports:

- unit/data_lifecycle/test_profile_deletion_source_integrity.py (60181ceb):
  constructor/ordering/retry/cancellation service boundary.
- integration/data_lifecycle/test_profile_search_integrity.py (aeeb3a73):
  real SQL graph cases with scoped no-DML trace; root source record51679c21.
- integration/data_lifecycle/test_delete_backup_no_resurrection.py (2059af34):
  real target-settled chain and exact verified fresh/adopted archive contents;
  root source record6b693b4b, originala09d37d0/diff98acc34a.

These are prepared source, NOT passing tests. Confirm dependencies and observe
intended behavioral RED, not import failures. Preserve original before copies.
Add genuine answered/rejected settled deletion + authenticated replay, in-flight
settlement before destruction and later worker drain, failed ledger/verification
rollback, consumed-proven-unsent ordering, exact DELETE row-count failures,
mixed/missing receipt lineage, global orphan/current-and-expired marker cases,
and real SQL pending-job integration before archive/job effects.

Main integration file: tests/integration/data_lifecycle/test_export_delete.py.
Required service-constructor adaptations also include tests/e2e/test_privacy_interrupt.py
and tests/security/test_deletion_completeness.py. Builder dependency-only caller
updates are the five owner test modules and named lifecycle test calls in the
preflight report; preserve their existing assertions. Add exact production
identity composition assertions in test_production_container_wiring.py.
Preserve and rerun the accepted ordinary and accounting regression modules.
Do not collect unrelated prepared Search Status persistence before its migration
and repository exist.

## Verification, safety and handoff

Use TDD with existing .venv/bin/python and synthetic scratch SQLCipher only,
after root transfers the sole runtime lane. No uv run/sync/install/download,
Git writes, network/browser/listener, robot/VPN/provider/native capture, real
credentials, installed database or external commissioning. All file edits,
before copies, reports and exact dirty-before diffs use apply_patch.

Run focused service, graph, transaction, composed pending and archive cases,
then the full affected deletion/ordinary/accounting/identity composition and
builder callers plus Ruff/format/mypy. Do not lower coverage or skip a required
case. Report actual commands, terminal handles, counts/warnings, intended RED,
GREEN, current hashes and remaining limitations. Root independent verification
and independent spec/quality review follow; do not self-accept.

Expected handoff artifacts:
profile-search-cleanup-implementation-report.md and
profile-search-cleanup-review.diff, with immutable profile-search-cleanup-before/
copies recorded before edits. Freeze owned paths and return runtime when done.
Do not mark full Phase 1, home readiness or future Search Status as complete.
