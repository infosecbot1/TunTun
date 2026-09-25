# Increment A I1 — genuine queued-before-claim cancellation witness

2026-09-23. EXPLICIT test-only writer/runtime release. Read this first, then
full independent implementation-review.md (0642fe2f) and root review-adjudication.md.
Both share search-status-workflow-start- prefix under .superpowers/sdd. Root has
fully read and corroborated the finding; no production change is requested.

## Exact ownership and prerequisites

All author and root runtimes TERMINAL. Root fresh233:231pass2knownI2fail
44321/eadbd5; Ruff15/format15 clean; mypy7 77180/99119c clean. Root aaa69e checks
all15 current files still match frozen manifest7310d901. All root runtime will
stop at this release. You alone own Python/SQL/test/statics until explicit handback.

Own ONE test source: tests/integration/search/test_search_operation_budget_drain.py,
exact baseline SHA256 b92babd020f61b0c9f51bbd5f75eaec42ff359ecb262c6bf8030b3f0f752ed54.
Capture dirty-before bytes and verify this hash before editing. No other source,
production, fixture, held draft or review report edit. You may write the named
new fix artifacts and append a concise final fix-evidence pointer/results to
search-status-workflow-start-implementation-report.md; preserve its existing text.
Root owns all remaining files. The separate validation-transitions draft is
HELD: no import/collection, even if __test__ is false. Do not run broad discovery.

## Required correction

Retain the existing claimed-before-close late-commit test and its complete
settlement/cleanup assertions unchanged in intent. Add a separate authentic
queued-before-claim case in this same module using its real search_harness,
_ObservedBudget, sessions.cancel and TurnDrain.wait. No tracked wrapper task may
hide missing ownership coverage. Hold allow_reserve, observe real reserve entry,
start cancellation/sealed drain, and BEFORE allowing reserve verify actual drain
is waiting, no tracked execute task, no scan/provider work and no cancellation
completion. A nonempty tracker assertion is supplemental, not the witness.

After release, exercise the genuine revoked ownership/bind/claim rejection; if
the native original entered, prove actual complete rollback/exit, not an outcome
DTO. Assert no new reservation, route, provider call or ledger from that request.
Do not restore the old invalid successful-first-claim-after-close expectation.
Preserve genuine cleanup/drain completion assertions for the intended full path.
Where D currently prevents them, leave the authentic test failure and report the
precise reached boundary; never expect owner_recovery_required merely to convert
missing successful cleanup into a passing test. Do not skip/xfail/filter away
those tests or construct terminal/ack/candidate/status rows for positive proof.

Read actual guard._reserve_search, handoff checks, tracker seal/drain, coordinator
cancel/reconciliation and reused helpers before editing. Exact error and original
entry behavior follow actual code; do not infer a rollback when rejection preceded
entry. Bounded observation waits surface premature owner failure and always
release independent gates in finally. Use actual retained task handles only.
Opaque primary preservation: no str/repr of secondary errors/overridden add_note.

The plan-mandated duplicate lexical shell finding I2 is explicitly adjudicated
to retain current separate original shells under user-delegated minor decisions.
Do not edit workflow.py or refactor transaction ownership. M1 warnings retained
for later scoped cleanup, not blanket suppression.

## Verification, artifacts and handback

Use TDD discipline for the test correction: explain the original missing witness,
run the focused new case and then the complete budget-drain module. Record actual
terminal handles, command, error/result and which preclaim assertions were reached.
A new test failing later genuine D is not a green integration claim. Preserve the
two existing tests' failure evidence. Ruff check/format-check touched source.
If an observer/shared helper change might affect global privacy's imported wrapper,
also run ONLY its previously authorized node:
tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan.
Do not run the full privacy suite. No full233 rerun required for a one-test-only
delta with unchanged production and other test bytes; report exact hash scope.

Write .superpowers/sdd/search-status-workflow-start-I1-fix-report.md, full-context
before-to-final patch and before/final manifest. Append final results/pointer to
the main A implementation report without overwriting chronological evidence.
Freeze source; independently verify final and before hashes. Explicitly return
sole runtime and source ownership only after every handle is terminal. Root
coordinates independent re-review and fresh affected proof. No commits.

No Git writes/new worktree, install/download/sync/uv run, network/browser/listener/
SSH/VPN/Reachy/capture, installed DB/Keychain/real credentials, process discovery/
PID kill or cleanup. Existing .venv/private synthetic SQLCipher only. No detached
tests or children. Never restart a live handle because a poll times out.
