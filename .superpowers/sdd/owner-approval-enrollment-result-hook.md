# Enrollment-create result hook feasibility

## Conclusion

The real enrollment repository already generates and returns the exact enrollment
ID in the caller-owned UoW. No new repository lookup, grant/subject inference, or
private-body read is needed. However, there is currently **no production
`identity.enroll` action provider and therefore no actual enrollment result path
into `ActionExecutor`**. The existing direct identity mutation path returns an
`EnrollmentSession` to `EnrollmentMutationCoordinator`, while the action executor
local-provider boundary accepts only `ActionReceipt`, which has no enrollment ID.

Under the adopted event placement—`ActionMutationCoordinator` records the signed
accepted-action event after exact local receipt persistence and proposal execution
but before audit/return—a narrow internal typed local-execution result is genuinely
needed. A new service port is not needed. The result carrier must preserve the
provider's exact returned `EnrollmentSession.id` until the coordinator writes the
event in the same UoW, then the existing outward API may continue returning only
`ActionReceipt`.

## Exact existing ID path

1. `SqlEnrollmentRepository.create` generates `enrollment_id = uuid4()` before
   insertion (`identity_repositories.py:1017-1034`).
2. The exact ID is inserted as `enrollment_sessions.id` with the consumed
   `auth.grant_id` as `auth_receipt_id` (`identity_repositories.py:1034-1054`).
3. After the insert succeeds, the repository returns an exact `EnrollmentSession`
   whose `id` is that generated ID (`identity_repositories.py:1055-1069`).
4. `EnrollmentService._request_in_active_uow` receives that session, appends the
   requested audit in the same UoW, and returns the session unchanged
   (`enrollment.py:339-393`).

`EnrollmentSession.id` is an exact UUID field in the existing domain model
(`domain/profile.py:158-170`). Therefore the desired fact already exists as a
typed result at the correct transaction boundary. It must not be reconstructed
from `subject_id`, `grant_id`, the audit private fields, or a later query.

The direct `EnrollmentMutationCoordinator.request` path passes the session through
and commits (`enrollment.py:396-432`), but that coordinator is not an action
provider and is not invoked by `ActionExecutor`.

## The missing production bridge

The Phase-1 registry classifies `identity.enroll` and
`identity.enrollment.cancel` as database-local actions
(`provider_registry.py:10-29`). A local registration must expose async
`execute_in_uow` (`provider_registry.py:100-106,123-165`). Current production
composition creates the registry and `ActionExecutor`, then registers only the
memory local provider in `build_sqlcipher_action_memory_runtime`
(`action_memory.py:647-669,693-695`). Timer and lifecycle/backup providers are
installed elsewhere, but no source file declares an identity enrollment local
provider.

`ActionExecutor.prepare_in_uow` calls a database-local provider and immediately
treats its return as an `ActionReceipt`, validating only receipt fields
(`executor.py:352-379`). `ActionReceipt` contains receipt/proposal/household,
action, scope/resource, idempotency, outcome/reason, and time—no operation result
or enrollment ID (`packages/contracts/.../actions.py:826-836`). The executor's
coordinator subsequently persists the receipt, marks the proposal executed, and
reaches the adopted event hook position at `executor.py:932-940`. By then the
enrollment ID would already have been discarded if the provider returned only a
receipt.

The request draft cannot supply the result ID: `IdentityActionDraft` explicitly
requires `enrollment_id is None` for `identity.enroll`; the resource is the target
subject, not the generated enrollment (`actions.py:425-450`). This is correct and
must remain unchanged.

## Minimal internal result shape

No additional callable “handler-result port” is justified. Add one frozen/slotted
internal value, colocated with the action executor/provider result types, for
example:

```python
@dataclass(frozen=True, slots=True)
class LocalActionExecution:
    receipt: ActionReceipt
    enrollment_id: UUID | None
```

Validation must require exact `ActionReceipt`, and exact UUID when non-null. The
executor must enforce the semantic shape against the already validated proposal:

- `identity.enroll` requires non-null `enrollment_id`;
- every other local action, including `identity.enrollment.cancel`, requires null;
- the identity provider must prove its returned `EnrollmentSession` is exact,
  requested, household/subject-bound to the proposal/command, and only then place
  its `id` in the result;
- existing local providers returning plain `ActionReceipt` may be normalized to
  `LocalActionExecution(receipt, None)` inside `ActionExecutor`, avoiding a broad
  provider rewrite.

`ActionExecutor.prepare_in_uow` must preserve this internal result instead of
collapsing it to a receipt. Its private `_ExecutorPort` result annotation changes
accordingly. `ActionMutationCoordinator.execute_in_uow` validates/persists the
contained receipt exactly as today, marks the proposal executed, then calls the
mandatory service-owned accepted-action event port with the carried
`enrollment_id` at the already-adjudicated point before receipt audit/return. It
then returns only the receipt to existing callers. This changes no public action
receipt schema.

The signed `ApprovalDecisionEvidence` gains nullable `enrollment_id`, with the
history service enforcing non-null **only** when the authenticated request action
is `identity.enroll`, and null for every other accepted action and every memory
decision. The low-level dataclass can enforce UUID/null type; action-specific
presence belongs in the service that opens the exact signed request and constructs
the event. The event writer must not accept caller-selected action semantics.

## Identity local provider

A new exact database-local provider is required. It should:

- accept the existing `EnrollmentService` and action receipt factory;
- close/revalidate the exact `ValidatedActionProposal` and require
  `IdentityActionDraft` with the existing action/resource shapes;
- construct `RequestEnrollment` from the validated draft and its exact
  `ActionBinding` for `identity.enroll`, then call
  `EnrollmentService.request_in_uow(uow, command, auth)`;
- construct `CancelEnrollment` and call `cancel_in_uow` for cancellation;
- validate the exact returned session against the command and current action;
- return `LocalActionExecution(receipt, session.id)` only for create and
  `LocalActionExecution(receipt, None)` for cancel.

It must not call `EnrollmentMutationCoordinator.request`, because that method owns
and commits a separate scope. The service's existing `request_in_uow` is the
correct primitive and enforces that the supplied UoW is the active mutation scope
(`enrollment.py:105-119`). This keeps enrollment insert, requested audit, grant
consumption, action receipt, proposal transition, accepted-action event, and
receipt audit in the one caller-owned action transaction.

## Exact minimal production paths

For the complete future hook, the smallest source manifest is:

1. **New** `apps/core/src/tuntun_core/services/actions/providers/identity.py` —
   exact identity local provider; returns the narrow typed result.
2. **Modify** `apps/core/src/tuntun_core/services/actions/executor.py` — define or
   consume `LocalActionExecution`, preserve it across `ActionExecutor`, and pass
   its nullable enrollment ID to the existing mandatory accepted-action history
   call at the adopted local hook. The public coordinator return stays
   `ActionReceipt | PreparedExternalExecution`.
3. **Modify** `apps/core/src/tuntun_core/services/actions/approval_evidence.py` —
   add the nullable signed `enrollment_id` field and its canonical one-wire-form
   handling/validation.
4. **Modify the accepted-action semantic port/service and SQL evidence repository
   paths chosen by Task3** — extend only the local accepted-action record/require
   calls and event serialization with `enrollment_id`; exact paths must be resolved
   against Task3's frozen output because the current checked source exposes only
   request-evidence port methods and no event repository methods.
5. **Modify** `apps/core/src/tuntun_core/bootstrap/action_memory.py` — construct
   the provider from the already supplied `identity_services.enrollments` and
   existing receipt factory, register it before registry sealing, and pass the
   mandatory accepted-action history dependency where Task3 requires it.

No change is needed in `identity/enrollment.py`,
`adapters/sqlcipher/identity_repositories.py`, `domain/profile.py`, the public
`ActionReceipt`, or `IdentityActionDraft`. Those existing types already produce
the exact result or correctly exclude it from the request.

If root changes the adopted architecture and permits the identity provider itself
to own signed history, it could record the event immediately after receiving the
session and avoid the result carrier. That would duplicate/couple event semantics
inside one provider and conflict with the already-adjudicated centralized
`ActionMutationCoordinator` hook. It is not the minimal path under current
authority.

## Executable real-SQL fixture

Use a new focused integration fixture alongside the action execution/evidence
tests, built from the existing private synthetic SQLCipher stack:

1. Build the real task-1 SQLCipher UoW factory and identity container with
   `task1_test_identity_keys`, then build the real action-memory runtime from the
   same factory/keys. Register the real identity local provider before sealing the
   action provider registry.
2. Seed one household owner/passkey authority, one active child profile with
   current guardian generation, and one real current FACE consent receipt. Stage
   a real format-1 `identity.enroll` action proposal whose validated
   `IdentityActionDraft` names the child and consent/profile versions but has no
   enrollment ID, as required by the contract.
3. Issue/consume the real passkey grant and call the actual
   `ActionMutationCoordinator.execute_in_uow` through its real caller-owned atomic
   scope. Do not call `EnrollmentService.request` separately and do not inject a
   fake provider result.
4. After commit, authenticate the signed accepted-action event and assert its
   `enrollment_id` equals both (a) the exact session ID returned inside the typed
   provider result witness and (b) the single actual `enrollment_sessions.id`
   inserted with `auth_receipt_id` equal to the original grant. Assert exact
   proposal/receipt/event/grant binding and `claim_id is None`.
5. Add an atomicity witness by installing a transaction-local failing trigger on
   the approval event insert, then execute a fresh proposal. The failure must roll
   back the enrollment row, consumed grant, action receipt, proposal executed
   transition, requested audit, and event. Cleanup must remove the trigger and
   close the actual factory even on failure.
6. For detached-association detection, complete one successful execution, record
   the authenticated event's exact `enrollment_id`, then in a controlled corruption
   transaction change that row's `auth_receipt_id` to another canonical UUID (the
   schema has no FK or uniqueness guarantee on that column). Retain a second
   legitimate enrollment for the same subject to prove subject equivalence is not
   used. Run the future Task5 selector/verifier: it must select the exact row by the
   signed enrollment ID and fail the whole history because the row's grant no
   longer equals the signed accepted grant. A grant-only selector would return no
   row for the detached enrollment and is therefore not an acceptable fixture
   outcome.
7. Trace SQL to forbid action draft ciphertext/private enrollment body reads in
   the history phase and to prove the selector performs an exact enrollment-ID
   lookup rather than a household/subject inventory scan.

The positive, rollback, and detached cases must use actual repository rows and
the actual signer/open path. A constructed `ApprovalDecisionEvidence` passed
directly to a pure verifier would not prove that the generated repository UUID
survives the action execution transaction.

## Source-feasibility verdict

The nullable signed `enrollment_id` is feasible and source-grounded, but only
after adding the missing identity local action provider and a narrow internal
local-execution result carrier. An additional callable result port is unnecessary;
the existing exact `EnrollmentSession` is already the authoritative result, and
the new carrier merely prevents its ID from being discarded before the adopted
same-UoW event hook.

This report does not adopt the field or authorize implementation. No existing
source, tests, plans, imports, SQL, Git state, process, network, or live system was
modified or executed.
