# Identity action scope diagnosis (read-only)

## Cause

Root's real three-test failure (57150 → e1e679) is consistent with a production ownership integration gap, not a fake enrollment ID, missing grant, or evidence failure. No additional execution/imports were performed for this diagnosis.

- `services/identity/enrollment.py:116–136` requires `self._scope.require_active_uow() is uow` before request/cancel work. This is a necessary caller-owned transaction guard.
- `services/identity/runtime.py:189–205` implements that scope with an **instance-local** ContextVar and task-owner check.
- `bootstrap/container.py:3739` creates that SqlIdentityMutationScope; lines 3788–3797 inject it into the actual EnrollmentService; lines 3834–3844 inject the same identity scope into identity/enrollment coordinators.
- `bootstrap/action_memory.py:674` instead gives action execution an AtomicMutationScope. `bootstrap/owner_mutations.py:180–198` constructs another AtomicMutationScope for owner mutation calls. Those scopes use a **different module-global** ownership ContextVar (`services/transactions/mutation_scope.py:25–34,44–73`). They deliberately share authority across Atomic scope instances, but not with SqlIdentityMutationScope.
- The accepted identity provider calls the correct original service with original caller UoW/auth (`services/actions/providers/identity.py:53–82`). Its caller is not inside the identity instance's scope. Matching SQL factory and UoW capabilities do not activate that separate ownership authority.

Thus removing the enrollment check, calling committing `request`, opening a second identity transaction, or privately setting its ContextVar would hide the mismatch and break the transaction contract.

## Smallest sound integration boundary

Unify **transaction ownership**, not identity authorization. The public enrollment service APIs and provider command/auth mapping can remain unchanged. The appropriate boundary is SqlIdentityMutationScope / AtomicMutationScope (with a narrowly typed composition adapter if necessary), not the action provider inventing authority.

Recommended bounded direction: let identity's scope participate in the same caller-owned mutation authority as Atomic scopes, retaining its typed IdentityUnitOfWork facade and existing standalone open/cleanup behavior. An identity `require_active_uow` may recognize an existing Atomic owner only when the current task and exact configured factory match; the enrollment service still checks exact UoW identity. Identity-open must publish/check the same ownership so reverse nesting is rejected too. No factory is called when using an already owned UoW; no commit/rollback is added by this lookup.

Important concrete gap to handle explicitly: Atomic's `_MutationAuthority` currently stores only UoW and owner, **not factory**; `require_active_uow` does not distinguish factories. Blindly delegating to any new AtomicMutationScope would accept another factory's active UoW. A sound shared boundary needs exact factory identity in the ownership record/read, or an equally explicit pre-bound owner capability; structural equality or merely having repository methods is insufficient. Same-factory separate Atomic instances must remain usable by action/owner composition.

Keep all active checks fail-closed: absent owner, inherited child-task context, wrong UoW, wrong factory, and nested identity↔Atomic opens. Reject copied contexts before opening a second factory. Reset ownership in finally on cancellation/errors; preserve original exception and cleanup notes. Do not convert ownership errors into standalone-open fallback (EnrollmentService's `_active_uow_or_none`, lines 272–282, currently treats designated absence errors as standalone eligibility).

Alternative with more plumbing: an explicit same-owner borrowing context on SqlIdentityMutationScope, validated against a factory-bound Atomic authority, entered by a composition adapter around only request/cancel. This avoids changing standalone identity ownership, but must additionally block nested opens in both directions and copied contexts; it needs provider/service wrapper wiring and more state. It is not a simple safe `set_active(uow)` method. Prefer the shared ownership boundary unless preservation tests reveal an incompatible invariant.

## Existing patterns and preservation

- Atomic already rejects nesting across scope instances and rejects copied child-task use/open before factory acquisition: `mutation_scope.py:49–56,64–73`; witnesses `tests/unit/transactions/test_mutation_scope.py:45–84`. It commits only when the coordinator explicitly commits and clears on cancellation (tests lines 87–125).
- Identity has a special post-open activation-failure unwind path (`runtime.py:235–275`). Preserve the primary error and exact UoW exit; its existing witness is `tests/integration/identity/test_subject_revocation_handlers.py:348–367`.
- Identity's existing task-local witness is lines 379–409 of that test module. It checks child use rejection and same-owner nesting; it does not establish shared Atomic/identity ownership or cross-factory denial.
- ConsentService uses the same identity scope for mutation methods (`services/identity/consent.py:417,511`), and ProfileService shares it via container construction. A shared scope fix affects their ownership plumbing, not their authority semantics, so preserve existing identity regressions rather than changing enrollment alone to ignore ownership.

## Exact prospective paths and tests (not released)

Likely production core: `services/transactions/mutation_scope.py` and `services/identity/runtime.py`; `bootstrap/container.py` only if explicit typed adapter/configuration is needed. Avoid edits to accepted provider, enrollment authorization, history, executor, or SQL repository. Existing factory identity must be the actual async_uow_factory passed at container.py:3740, not the separately wrapped read factory.

Required tests:

1. `tests/unit/transactions/test_mutation_scope.py`: same-factory recognition, wrong-factory denial, no extra factory entry, both directions of cross-scope nesting, inherited child task rejection, wrong UoW comparison, cancellation/exception cleanup, no implicit commit.
2. `tests/integration/identity/test_subject_revocation_handlers.py`: preserve identity task locality and post-open activation rejection cleanup; add actual shared-boundary ownership proof if housed here.
3. `tests/integration/actions/test_owner_approval_identity_history.py`: existing three real tests (lines 221,279,361) must pass without fixture context injection: real generated ID/current consumed grant, full rollback after failed evidence write, detached original enrollment selection. Extend actual cancel/current authority negatives as Task3 requires.
4. Preserve real owner/action assembly and identity enrollment/consent/profile mutation regressions because their shared scope instance remains an ownership authority.

No new authentication policy, public DTO, transaction factory, commit, or enrollment capability is needed. The precise shared-authority API and its error vocabulary require a bounded implementation brief before source release; this report is diagnosis/options only, not a claim that a proposed fix has been verified.
