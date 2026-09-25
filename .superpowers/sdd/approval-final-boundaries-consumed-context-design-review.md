# Consumed-context final boundary: bounded pre-design review

**Source-feasible for this one definition / two branches, subject to an exact proposal and reachability evidence. Not blanket migration or native approval.** No successful enrollment/family qualification capability is inferred. Shared helpers must remain unchanged.

Read the original target, identity-history mapper/coordinator/consent/state helpers, accepted views harness/stager, consent-view `_receipt`/`_write`, real enrollment request/ownership/scope source, and current next-inventory/reachability artifacts. The existing inventory's raw-engine description of `_face_consent` is stale and must be corrected alongside the exact proposal.

## Necessary local adapter and phase discipline

`_face_consent` is synchronous but calls the now-async consent-view `_receipt` without awaiting it and supplies an `engine` field where `_write` requires `factory`. Leaving `_coordinator(h)` at its default would therefore hand its mapper a coroutine, not genuine consent. This is a real source incompatibility, not missing family qualification.

For this target only, await existing `_receipt` with `SimpleNamespace(factory=h.factory, household=h.context.principal.household_id, owner=h.context.principal.subject_id, keys=h.keys, clock=h.clock)`, subject `h.child_id`, `child=True`; pass the resulting exact receipt explicitly as `_coordinator(h, consent=consent)`. Preserve its FACE purpose, signer, guardian generation, policy/disclosure, original clock-relative times and literal committed insertion. Do not fabricate a trusted receipt or repair shared `_face_consent`/`_coordinator` for unrelated legacy callers.

The async receipt helper already awaits `_write`, which wraps one committed `_canonical_sql` in its own `_canonical_await`. Its callback returns None; only the signed receipt data returns after committed exit/settlement. It must run with no active original/mutation context and before target preparation.

The clearest candidate sequencing is three nonoverlapping existing-primitives phases: canonical accepted-harness composition; awaited `_receipt` called directly outside another canonical exercise (its internal writer supplies canonical ownership); then canonical target prepare/branch/readback exercise. Require observation at phase boundaries and after the final exercise. Keep the same fixture-owned factory, keys, clock, authority and genuine service graph; no opened original, transaction, task-owned mutation context or worker crosses phases. A retained harness/service reference does not transfer fixture ownership or authorize direct engine use.

This is a suggested exact-proposal shape, not implicit approval of a new lifetime abstraction. It uses existing finite canonical waits separately and must not be described as a single ten-second total bound. If the author instead chooses a nested canonical receipt call, explicitly prove the parent has no active original/mutation authority and review parent/child settlement/cancellation behavior; do not treat nesting itself as automatically unsafe or automatically qualified. Neither approach may change shared guards or timeout constants.

## Real rejection and transaction invariants

Source order supports the reachability addendum's core conclusion. Public `EnrollmentService.request` first validates privacy/fresh passkey/binding parameters, resolves or opens its actual scope, and calls `require_direct_entry_in_uow`. That method requires the identical active UoW and calls the real `SqlEnrollmentActionOwnershipBoundary.require_unstaged_in_uow`. The boundary checks table presence, queries the prepared binding's exact proposal UUID, then raises `PermissionError("staged_action_requires_action_coordinator")` for the staged row. `_request_in_active_uow`—including current profile/consent and later family qualification—is never reached on that denial.

The target's real coordinator prepare and WebAuthn verification must complete before the expected-error window. A preparation/consent/binding failure must fail the test, not substitute for the intended public-request rejection.

- **Active:** snapshot before consumption; keep `scope.open`, `consume_in_uow`, public request and unconditional `finally: rollback()` on the same canonical task and exact original. Public request reuses it; it is not a nested transaction. No child `_canonical_await`, new `owner_original` or state read may be introduced inside that open scope. A copied task-bound ContextVar would test a different failure.
- **Owned:** consume and commit in the first real scope, exit/clear its authority, then take the baseline. The public request must own a new original on the same calling task and fail before enrollment. Preserve committed consumption through its failed request.
- Read the unchanged `_rollback_state` inside separate awaited rollback-owning `_canonical_sql` callbacks only outside those active scopes. It already detaches enrollment/event rows, action status/receipt, consumed timestamp, action-receipt count and ordered audit rows into tuples/scalars. Keep all literal SQL and complete equality oracles. There are three source read sites across the conditional, but only two reads per executed branch; do not inflate execution counts.

## Minimal meaningful witness

Use a test-local, tightly scoped instance-method observation around the public request: delegate the real action-ownership call unchanged, record its exact binding/UoW, and make any family qualification call fail visibly. Require the exact rejection args `("staged_action_requires_action_coordinator",)`, exactly one ownership observation, no family call, and the prepared proposal UUID. Do not call this “error identity” unless the actual delegated exception object is captured and identity-compared; an args check proves the exact reason, not object identity.

In active mode compare observed UoW identity to the still-open `uow`. In owned mode require a different original from the committed one, recorded by the sole case custody for the actual canonical task; prove its terminal release after the failed public request. Keep observation references local for identity/proof only, not as foreign cleanup authority. Restore patches before later work via a bounded local monkeypatch context; do not patch shared classes, manufacture ownership/family success, or replace production request.

The witness supplements, never replaces, the unchanged transaction/equality assertions. A source-extracted model can check call order/branch selection and scope identity using explicit synthetic seams; only focused native results can establish the real prepared action, consumed auth, queried staged row and actual rollback/commit/release behavior. Broad `PermissionError` alone is insufficient because earlier auth/privacy or missing-family denial would otherwise satisfy it.

## Scope stop

Preserve `scope_kind=("active", "owned")`, the real public request, original active rollback versus owned commit/baseline position, all state fields and final custody observation. No shared helper repair, positive enrollment, family-qualified fixture composition, schema rename/replay case, provider dispatch, biometric capture or home/installed claim belongs to this slice. Await the complete exact target/import/phase/instrumentation proposal before implementation acceptance.

Only shell/source/design reads and this Markdown review. No source edit, Python/import/static/model/native/test/Git/network/installed execution.
