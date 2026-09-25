# Owner approval coordinator ordering — test authoring note

Status: **authored and statically clean; intentionally unexecuted**.

## Scope

Created only:

- `tests/unit/actions/test_approval_history_coordinator.py`
- this note

No production or existing test file was changed. I read Task 2 of the action-event
implementation brief, the mandatory preflight adjudication, and the corrected
Task 1 initial-state adjudication at
`.superpowers/sdd/owner-approval-action-event-task1-initial-state-adjudication.md`.
The tests use the frozen public three-method history interface and require the
future coordinator constructor's explicit `history=` argument.

## Authored witnesses

The new module contains strict real-`ActionMutationCoordinator` ordering tests
for:

1. initial-history denial before grant consumption, executor preparation,
   receipt/proposal writes, audit, return, or commit;
2. successful local execution using the exact caller UoW/proposal and an exact,
   fully equal normalized auth context, with
   preflight before consumption and record after receipt storage/mark-executed
   but before receipt audit, returning only the public `ActionReceipt` from a
   `LocalActionExecution` carrier;
3. local record failure after storage staging but before audit/return/commit,
   without claiming that pure doubles prove database rollback;
4. local receipt replay requiring receipt-bound original history before fresh
   grant consumption and without preflight, record, or provider preparation;
5. pending, sent, and ambiguous retained external claims, each with positive and
   denial cases requiring claim-bound/receipt-null original history before return
   and with zero new consumption/preparation/writes/audit/commit;
6. a newly created external claim recorded with its exact claim ID and original
   auth, null receipt/enrollment, before the prepared audit.

One shared event recorder asserts complete order. The history double has an
explicit expected-operation queue, identity assertions for the caller UoW and
staged proposal, and exact-type/full-value assertions for the normalized auth,
claim, receipt, and enrollment arguments; unexpected calls fail. Other
collaborators likewise validate their complete expected values. No sleeps,
private production-field mutation, signed-evidence
fabrication, authentication oracle, or permissive success fallback is used.

## Static verification

Per the authoring hold, I did **not** run pytest, import, collect, SQL, mypy, or
any production graph. Therefore this note makes no behavioral RED/GREEN claim.
The first execution must wait for root's release after Task 1 and constructor
wiring are stable.

The first attempted static command was issued from `apps/core`, where `.venv`
does not exist, and terminated with four `no such file or directory` messages;
it did not inspect or execute code. Reissued from the worktree root:

```sh
.venv/bin/ruff check tests/unit/actions/test_approval_history_coordinator.py
.venv/bin/ruff format tests/unit/actions/test_approval_history_coordinator.py
```

The initial check identified one unused `Self` import. Formatting completed; the
import was removed with `apply_patch`. Final terminal commands:

```sh
.venv/bin/ruff check tests/unit/actions/test_approval_history_coordinator.py
# All checks passed!

.venv/bin/ruff format --check tests/unit/actions/test_approval_history_coordinator.py
# 1 file already formatted
```

All static commands are terminal. No test/process handle exists.

### Source-grounded auth allocation correction

Root confirmed that production `_require_exact_auth_context` reconstructs and
returns a new exact `AuthContext` after strict validation. The two test doubles
that receive this normalized context originally required Python object identity,
which would have caused fixture failure before exercising history ordering. Under
the explicit test-only correction, both now require `type(auth) is AuthContext`
and full model equality. This retains exact grant, subject, binding, assurance,
source, and consumed time without incorrectly constraining object allocation.
No production behavior changed and this is not behavioral RED.

Final scoped static rerun from the worktree root:

```sh
.venv/bin/ruff check tests/unit/actions/test_approval_history_coordinator.py
# All checks passed!

.venv/bin/ruff format --check tests/unit/actions/test_approval_history_coordinator.py
# 1 file already formatted
```

## Frozen hash and next gate

- `tests/unit/actions/test_approval_history_coordinator.py` —
  `1f5c77eb58347c3268569c2d6c6e60fcb1711a8acf5756146cddb61750f321e6`

After production release, run this new module first and require a behavioral RED
caused by missing/misordered coordinator history integration, not constructor or
fixture drift. Any fixture-only mismatch must be corrected before counting RED.
Then rerun the complete module after implementation and include it in Task 2's
existing coordinator/integration gates. Real storage authenticity, rollback, and
provider effects remain owned by the separate SQL/integration witnesses.
