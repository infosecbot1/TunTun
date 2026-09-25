# Root reproduction: cancellation budget ordering

2026-09-21, source/offline only. Root read the actual coordinator cancellation
barrier and tests/integration/test_turn_cancellation.py. Confirmed it starts
budget reconciliation concurrently with tracked-task join.

Root80558 terminal exit1 used real TurnCoordinator and existing synthetic
Reachy/budget fixtures. One registered task signals entry, catches cancellation,
waits on an explicit release event, then records work_drained. Budget records
budget_scan and signals entry. After both events are observed, root releases and
joins the task and cancellation owner; no lingering task or timing sleep.
Observed order: ['budget_scan', 'work_drained']; required order was reversed.
AssertionError: budget scan precedes admitted work drain.

This is actual control-flow RED, not a real SQL late-reservation test yet. No
production fix or full quiescence proof. A durable budget fixture must additionally
hold an admitted reservation transaction and prove terminal scanning sees it.
Next coordinated repair should initiate Reachy stop early, cancel/join registered
tasks fully, then reconcile. Stubborn tasks must leave cleanup unqualified rather
than allowing scan completion. Existing PTT/search/detached ownership gaps still
require real operation-lifetime tracking; coordinator ordering alone is insufficient.

No source edits by this diagnostic. No Git/install/live/credentials operations.

## Failed empty join is also accepted incorrectly

Root's second offline diagnostic (terminal exit1, chunkf70b30) kept the real
coordinator cancellation barrier and synthetic budget/Reachy, with an empty
registered-task set. Only _join_tracked was replaced by a test-only async function
raising RuntimeError("injected join observation failure"). Observed blocked=False,
state='idle', budget_scans=1; assertion that a failed join must remain blocked
failed. The current except path copies tasks=() into stubborn_tasks and later
mistakes its emptiness for a successful drain. The ordering repair must retain
an explicit join-failure condition and reject completion even for an empty set.
No source changes; no live work or leaked tasks.
