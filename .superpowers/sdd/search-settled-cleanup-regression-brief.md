# Settled-search cleanup — bounded regression release

2026-09-22. TEST-ONLY source and runtime release. This is a prerequisite repair
for complete source-connected Search Status, not a new retained-history policy.

Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Exact scope

Read the complete search-status-settled-route-lifecycle-adjudication.md first,
including its superseding final supplement (SHA256
8d772c77b835eb50006b5a303eec7fd890a3d6fccaade943ce0b473139a1a89b).
Root fully read it inb8cf2e+684455 and adopts its ordinary-cleanup and generic
dependent-record deletion interpretation under delegated minor-design authority.
Do not invent retention durations, receipt tombstones or an audit-source contract.

You may edit ONLY tests/integration/search/test_search_receipts.py, plus your
report and before-relative diff below. Preserve the existing tests/helper bodies
except narrow imports/new regression placement. Root's exact before-copy is
.superpowers/sdd/search-settled-cleanup-before/test_search_receipts.py,
SHA256 c6ddaa1d24fa56a0926144c8e9c4f0d134bdcbb026b88c9b7142f24e0e3862e8,
byte-equality verifiede90f78. Never edit this copy.

Production, migrations and other tests are read-only. Full source repair requires
a subsequent root brief covering ordinary cleanup and distinct profile deletion;
do not fix production yet or run an unrelated suite.

## Required reproduction

Add one two-outcome parametrized test named
test_completed_receipt_survives_ordinary_turn_close, for
answered_with_citations and no_accepted_public_sources.
Use this module's real _settled_route, _store and _draft plus the existing rejected
draft pattern. Keep actual BudgetGuard reserve/claim/send/finish/settle, authenticated
usage/price/ledger evidence, real ControlledSearchReceiptStore and real SQLCipher
UoW. Do not replace these with DTO rows or mocks.

Persist the receipt, prove route/receipt/ledger initially reopen, then call actual
SearchRouteTurnLifecycle.close_turn(turn_id=route.turn_id, reason="cancel") with
the real SearchRouteRevocationEffects and outbox using the same factory/clock.
After cleanup require the same exact receipt still loads, the route still reopens,
the real receipt store can reverify/idempotently record the original draft, and
accounting facts remain unchanged. Capture the defect as an assertion/rejection
at the production route/receipt boundary, not a setup or fixture error.

This ordinary-close test must not change profile deletion semantics, add a status
index that does not yet exist, introduce skip/xfail, or weaken existing unsent
cleanup expectations. Later profile-deletion and backup regression gates remain
required and are NOT covered by these two cases.

## Runtime, evidence and return

You own sole Python/SQL for this bounded test-only RED run; root has no live
runtime. Existing local virtualenv and synthetic private SQLCipher only.

Run:
.venv/bin/python -m pytest tests/integration/search/test_search_receipts.py -q -k completed_receipt_survives_ordinary_turn_close -m "not live_cloud and not reachy_hardware"

Expected result is exactly two behavioral failures on current settled cleanup.
Inspect both failure traces and establish why they are the intended defect.
If fixtures/setup fail, correct only test construction before claiming RED. Do
not reinterpret a setup/import/missing-dependency failure as the defect. Do not
change production or suppress warnings. Avoid rerunning full unrelated tests.

All edits/artifacts via apply_patch. No Git writes, installs/sync/downloads,
network/browser/listeners/SSH/VPN/Reachy/providers/native capture/installed DB/
Keychain/credential use. Do not spawn reviewers or other agents.

Write .superpowers/sdd/search-settled-cleanup-regression-report.md with the exact
command, terminal output/handles, exception/path, test and inspected production
hashes, changed paths and remaining repair scope. Write a complete before-relative
diff via apply_patch at .superpowers/sdd/search-settled-cleanup-regression-review.diff.
Return concise status and explicitly return the runtime lane. The expected RED
is evidence for the next repair, NOT accepted implementation or a passed test gate.
