### Task 1: Enforce prepared authority at confirmation/PIN grant issuance

**Files:**
- Modify: `apps/core/src/tuntun_core/services/auth/owner_passkeys.py`
- Modify: `apps/core/src/tuntun_core/services/auth/local.py`
- Test: `tests/integration/storage/test_production_owner_passkeys.py`
- Test as needed: `tests/integration/identity/test_local_authentication.py`
- Only if needed for a shared typed repository rule: `apps/core/src/tuntun_core/services/auth/persistence.py` and `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py`.

**Interfaces:** Existing `PreparedMutationRepositoryPort.require_for_session(prepared_mutation_id, admin_session_id, idempotency_key, *, now)` enforces identity and time, but not open state. Existing `LocalAuthenticationService.verify_owner_pin(response, principal)` serves other callers and must retain compatibility. `ProductionOwnerPasskeyAuthService.confirm` and `verify_pin` have the prepared id and idempotency key needed for a new narrowly typed verification entrypoint.

- [ ] Read `.superpowers/sdd/owner-step-up-expiry-audit.md`, the two service methods and local-auth final transaction helpers. Confirm the current flow against this plan; report contradictions before editing.
- [ ] Add synthetic lifecycle acceptance tests before production edits. Parameterize confirmation/PIN over future-created, expired-open and exact-expiry preparations; assert stable rejection, zero new grants and zero challenge creation when invalid at entry. Add valid confirmation/PIN controls verifying the exact binding and expected assurance. Reuse the existing `_seed_prepared_action`, `_owner_service`, `_local_auth`, synthetic owner and temporary SQLCipher helpers.

```python
with pytest.raises(PermissionError, match=expected_error):
    await issue_prepared_step_up()
assert grant_count_after == grant_count_before
assert challenge_count_after == challenge_count_before
```

- [ ] Run only the new acceptance cases before the repair and record the expected missing-validation failures. Do not build an exploit script, network reproduction or attack workflow.
- [ ] Gate initial owner-service binding derivation with the existing repository and explicit state validation, using the trusted clock after entering that transaction. Keep exact session/key/proposal binding and current principal checks.

```python
prepared = await uow.prepared_mutations.require_for_session(
    request.prepared_mutation_id,
    context.principal.admin_session_id,
    request.idempotency_key,
    now=now,
)
if prepared.state != "open":
    raise PermissionError("prepared_mutation_required")
```

- [ ] Add the owner-prepared local-auth entrypoint with exact typed response/principal/prepared-id/key arguments. Revalidate admin/current owner and exact prepared scope before KDF and again inside the final locked UoW before `_verify_snapshot_in_uow` inserts a grant. Require the local challenge to be a matching confirmation or PIN ceremony, its subject/household/session/idempotency/proposal to agree, and the prepared authority generations/access mode to remain consistent with the principal. Check open state independently of time. No arbitrary callback and no import cycle from local auth to owner service.

```python
async with self._uow_factory() as uow:
    final_now = self._clock.now()
    await uow.admin_sessions.require_principal_in_uow(principal, final_now)
    prepared = await uow.prepared_mutations.require_for_session(
        prepared_mutation_id, principal.admin_session_id, idempotency_key,
        now=final_now,
    )
    if prepared.state != "open":
        raise PermissionError("prepared_mutation_required")
    if prepared.proposal_id != snapshot.challenge.binding.proposal_id:
        raise PermissionError("prepared_mutation_scope_conflict")
    # Complete exact binding/current-owner checks before the existing verifier.
    # Its existing failure-accounting commit behavior and successful grant commit
    # remain within this same locked transaction.
```

- [ ] Add deterministic trusted-clock/final-UoW tests for a preparation expiring during PIN verification and while acquiring the final lock for both confirmation and PIN. Assert zero persisted grants. Exercise final prepared-state/proposal-scope drift and confirmation admin-session revocation with existing fixture/state helpers. Use event-controlled or existing UoW hook patterns, not sleeps; preserve real persistence and real credential verification where practical.
- [ ] Run the focused new cases, then both complete touched integration test modules once. Run Ruff check/format on changed files and strict mypy on changed production modules; repair only task-caused issues. Record known upstream warnings instead of hiding them.

```sh
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py
git diff --check
```

- [ ] Self-review and write full changes, test-first evidence, commands/results and concerns to `.superpowers/sdd/owner-prepared-issuance-report.md`. Do not commit. Controller will independently review the delta against pre-turn snapshots, then run broader owner/recovery/API compatibility selections before acceptance.
