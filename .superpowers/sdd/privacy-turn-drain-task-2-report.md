# Task 2: Real late-reservation cancellation regression

Status: DONE, pending independent review. No commits, no production edits.
Owned new file: tests/integration/budget/test_turn_cancellation_drain.py.

## Implementation

Uses private fully migrated SQLCipher `route_database`, actual AsyncUnitOfWorkFactory,
actual BudgetGuard reserve/reconcile, fixture catalog/reviews/synthetic evidence key.
Physical Reachy is explicitly synthetic. A narrow observing budget port delegates
unchanged to real reconcile_turn, records actual task.done(), and retains requests.
No manual seeded rows, supplied proofs or fake settlement/receipt.

The admitted task is registered before cancellation. Its cancellation cleanup is
gated before actual reserve and after actual commit. A delegating `_join_tracked`
wrapper signals join entry. A synchronous `_spawn_owned` observer records actual
budget creation before work termination. Old code creates it before the join task
runs; the scheduler driver waits for that actual early scan to finish, then opens
the reservation gate. Repaired code has not created a scan and independently opens
the same gate. Final assertions are unconditional on that scheduler branch.

Reads durable intermediate reserved/not_claimed/order1 row, exact canonical binding
and zero provider/cost rows before releasing cleanup. After real cancellation,
checks observed terminal work, released/finished/order1 row, no charge, non-null
reconciled timestamp, unchanged canonical binding, no provider/cost rows, one empty-
proof request, IDLE/no active turn/no tracked attempts and harmless real empty-
proof replay with identical durable state.

Every gate releases in finally and known task/cancellation joined boundedly;
the fixture closes UoW executor before SQLCipher engine. The test-only 5-second
join bound allows the gated database reads; production settings are unchanged.

## TDD and static evidence

- Root50202 initial behavioral RED:1failed1 inherited LangGraph warning0.57s.
- Self-review found a latent post-RED assertion using tuple instead of the actual
  frozenset return type; fixed before production GO. Source check also corrected
  plan terminal phase to finished, matching existing real release behavior.
- Root57774 `.venv/bin/pytest tests/integration/budget/test_turn_cancellation_drain.py -vv --tb=short`
  terminal1failed1warning0.64s against unchanged production source, final full diff:
  `([False], ('reserved', 'not_claimed')) != ([True], ('released', 'finished'))`.
- Root99588 same path `-q --tb=short`, repaired source: terminal1passed1warning0.52s.
- `.venv/bin/ruff check tests/integration/budget/test_turn_cancellation_drain.py` passed.
- `.venv/bin/ruff format --check tests/integration/budget/test_turn_cancellation_drain.py` passed.

Warnings are inherited LangChainPendingDeprecationWarning; no warning suppression.
Self-review: no missing fixture API, real durable states and no false global proof.
Only coordinator registered-task scope is tested; full privacy/global/PTT/search/
home readiness remains unverified. No other file owned by Task2 changed.
