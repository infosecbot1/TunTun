# Identity Local Action Provider — Independent Review

## Review basis

Read in full:

- Task 3 of `.superpowers/sdd/owner-approval-action-event-implementation-brief.md`
- `.superpowers/sdd/owner-approval-enrollment-result-hook.md`
- `.superpowers/sdd/owner-approval-local-execution-root-final.md`
- `.superpowers/sdd/owner-approval-identity-provider-task-report.md`
- `apps/core/src/tuntun_core/services/actions/providers/identity.py`
- `tests/unit/actions/test_identity_provider.py`

I also traced the actual `EnrollmentService.request_in_uow` / `cancel_in_uow`, `RequestEnrollment`, `CancelEnrollment`, `EnrollmentSession`, `IdentityActionDraft`, binding/scope validators, receipt validator, and SQL enrollment repository return contracts needed to judge this pure slice.

Frozen hashes matched at review time:

```text
930e95a024345fe6ae6ed9e631ce78e853aa1944e6c8f877e66d4d481d50be51  apps/core/src/tuntun_core/services/actions/providers/identity.py
c7a6aac431417463a50d8d97a73b15e801c9122eb52d9ab51599824287711722  tests/unit/actions/test_identity_provider.py
```

This was source-only review. I did not import or execute tests, SQL, or composition.

## Verdict

**Spec Compliance: Approved for the pure identity-provider slice.**

**Task Quality: Approved.**

No Critical, Important, or Minor finding.

## Findings

None.

## Review evidence

- The provider exposes the exact two production service primitives and the closed identity action-name set (`identity.py:24-36`). Both constructor dependencies are mandatory; there is no default/no-op path (`identity.py:38-42`).
- Input validation requires exact `ValidatedActionProposal`, `IdentityActionDraft`, `ActionBinding`, nested `Commitment`, and `AuthContext` types, then strictly reconstructs both Pydantic values before use (`identity.py:94-115`). It recomputes the action resource scope and compares every auth/proposal binding field through the existing constant-time binding verifier (`identity.py:116-119`). The negative matrix covers wrong outer/nested types, model-copy bypasses, scope, draft shape, auth shape, all binding fields, and commitment substitution before either collaborator is called (`test_identity_provider.py:254-317`, `374-402`, `420-432`).
- Create maps the exact validated target, `Modality`, profile version, consent receipt, binding, and reenrollment interval into the real `RequestEnrollment`; cancel maps only the exact subject, enrollment ID, and binding into `CancelEnrollment` (`identity.py:44-78`). These shapes match the domain contracts at `domain/profile.py:143-155`. The four create/cancel × face/voice positives verify the command fields, actor/target distinction, and action dispatch (`test_identity_provider.py:151-178`).
- The original caller-owned UoW and original `AuthContext` are passed unchanged to only `request_in_uow` or `cancel_in_uow` (`identity.py:56-78`; `test_identity_provider.py:165-178`). The strict enrollment double rejects any alternate convenience API, and the provider contains no UoW factory, context manager, commit, current-authority lookup, or nested transaction. Fresh passkey, privacy, current guardian generation, consent, profile version, parameter binding, and active-UoW checks remain in the actual `EnrollmentService` (`services/identity/enrollment.py:116-154`, `302-393`) rather than being weakened or substituted here.
- Returned sessions must be exact `EnrollmentSession`, are reconstructed from every declared field with strict validation, and must remain value-identical (`identity.py:121-136`). Both actions require exact household/target and state; create additionally binds modality, consent receipt, and reenrollment days, while cancel binds the exact requested enrollment ID (`identity.py:137-149`). Tests exercise nonmodels, subclasses, malformed model copies, create mismatches, cancellation ID mismatch, and validation before receipt creation (`test_identity_provider.py:181-251`, `405-417`).
- The repository's real create path generates `uuid4()`, inserts it, and returns that same ID in `EnrollmentSession` (`identity_repositories.py:1017-1069`). The provider creates no UUID and returns `session.id` directly only for `identity.enroll`; cancellation carries `None` (`identity.py:79-92`). The positive test asserts that exact returned ID reaches `LocalActionExecution` (`test_identity_provider.py:151-164`). This is the correct pure mapping boundary and does not invent grant/subject equivalence.
- Receipt creation occurs only after a valid service result. The result is passed through the existing exact receipt validator against proposal, household, action, scope, resource, and idempotency fields before constructing the already-accepted frozen carrier (`identity.py:79-92`). Tests cover service/receipt failure ordering, all receipt binding fields, malformed receipt values, and nonreceipt results (`test_identity_provider.py:319-371`, `435-444`).

## Qualifications / cannot verify in this component

- This approval does not prove that production composition registers the provider, that `ActionExecutor` preserves the carrier, or that `ActionMutationCoordinator` signs the generated enrollment ID. Those remain mandatory later integration work.
- Pure doubles cannot prove the ID was generated by the SQL repository, that the enrollment insert and accepted-action event share one real transaction, or that event-insert failure rolls back enrollment, grant consumption, receipt, proposal transition, and audits. The adopted real-SQL integration witness remains required.
- This component does not prove detached-enrollment association detection or later history selection. It only preserves and returns the exact service result ID needed by those later checks.
- The reported author gate (66 pure tests and statics) was not rerun during this read-only review; root owns fresh verification.
