# Owner prepared-action issuance expiry implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Issue owner confirmation/PIN grants only while their exact prepared action and admin authority are current in the grant transaction.

**Architecture:** Reuse the existing prepared repository's half-open validity window and the local authentication service's final locked transaction. Keep generic local authentication and the separate WebAuthn/recovery ceremonies unchanged; add a narrowly typed owner-prepared verification path rather than an arbitrary callback or post-issuance check.

**Tech Stack:** Python, existing async UoW services and SQLCipher repositories, pytest, Ruff, strict mypy. No new dependencies.

**Status:** Completed and independently approved on2026-09-20, uncommitted. Root verified327 tests plus Ruff/format, strict mypy, compilation and diff checks. Evidence: `.superpowers/sdd/owner-prepared-issuance-checkpoint.md`.

## Global Constraints

- Preserve all pre-existing dirty work; do not stage or commit.
- Use only synthetic test databases/credentials. No real database, Keychain, hardware, provider, network install, deployment, or production activation.
- No grant is inserted unless the exact prepared mutation is `open`, `created_at <= final_now < expires_at`, belongs to the same live admin-session/idempotency scope, and still names the challenge binding's proposal in the same final transaction that inserts the grant.
- Sample final trusted time after acquiring the final UoW. A cleanup sweep is not authority and a post-return check cannot undo grant issuance.
- Preserve current owner/subject/profile/session authority and exact binding checks. No caller-provided authority or persisted browser recovery tokens.
- Keep PIN KDF work outside database transactions; preserve admission limits, credential revalidation, failure accounting and cancellation behavior.
- Preserve generic local confirmation, generic PIN, owner PIN credential-management callers, WebAuthn, recovery and existing replay/execution semantics.
- Browser UI/retry design and installed-service composition are outside this repair.

### Task 1: Enforce prepared authority at confirmation/PIN grant issuance

**Files:**
- Modify: `apps/core/src/tuntun_core/services/auth/owner_passkeys.py`
- Modify: `apps/core/src/tuntun_core/services/auth/local.py`
- Test: `tests/integration/storage/test_production_owner_passkeys.py`
- Test as needed: `tests/integration/identity/test_local_authentication.py`
- Only if needed for a shared typed repository rule: `apps/core/src/tuntun_core/services/auth/persistence.py` and `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py`.

**Interfaces:** Existing `PreparedMutationRepositoryPort.require_for_session(prepared_mutation_id, admin_session_id, idempotency_key, *, now)` enforces identity and time, but not open state. Existing `LocalAuthenticationService.verify_owner_pin(response, principal)` serves other callers and must retain compatibility. `ProductionOwnerPasskeyAuthService.confirm` and `verify_pin` have the prepared id and idempotency key needed for a new narrowly typed verification entrypoint.

- [x] Read `.superpowers/sdd/owner-step-up-expiry-audit.md`, the two service methods and local-auth final transaction helpers. Confirm the current flow against this plan; report contradictions before editing.
- [x] Add synthetic lifecycle acceptance tests before production edits. Parameterize confirmation/PIN over future-created, expired-open and exact-expiry preparations; assert stable rejection, zero new grants and zero challenge creation when invalid at entry. Add valid confirmation/PIN controls verifying the exact binding and expected assurance. Reuse the existing `_seed_prepared_action`, `_owner_service`, `_local_auth`, synthetic owner and temporary SQLCipher helpers.

```python
with pytest.raises(PermissionError, match=expected_error):
    await issue_prepared_step_up()
assert grant_count_after == grant_count_before
assert challenge_count_after == challenge_count_before
```

- [x] Run only the new acceptance cases before the repair and record the expected missing-validation failures. Do not build an exploit script, network reproduction or attack workflow.
- [x] Gate initial owner-service binding derivation with the existing repository and explicit state validation, using the trusted clock after entering that transaction. Keep exact session/key/proposal binding and current principal checks.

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

- [x] Add the owner-prepared local-auth entrypoint with exact typed response/principal/prepared-id/key arguments. Revalidate admin/current owner and exact prepared scope before KDF and again inside the final locked UoW before `_verify_snapshot_in_uow` inserts a grant. Require the local challenge to be a matching confirmation or PIN ceremony, its subject/household/session/idempotency/proposal to agree, and the prepared authority generations/access mode to remain consistent with the principal. Check open state independently of time. No arbitrary callback and no import cycle from local auth to owner service.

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

- [x] Add deterministic trusted-clock/final-UoW tests for a preparation expiring during PIN verification and while acquiring the final lock for both confirmation and PIN. Assert zero persisted grants. Exercise final prepared-state/proposal-scope drift and confirmation admin-session revocation with existing fixture/state helpers. Use event-controlled or existing UoW hook patterns, not sleeps; preserve real persistence and real credential verification where practical.
- [x] Run the focused new cases, then both complete touched integration test modules once. Run Ruff check/format on changed files and strict mypy on changed production modules; repair only task-caused issues. Record known upstream warnings instead of hiding them.

```sh
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py
git diff --check
```

- [x] Self-review and write full changes, test-first evidence, commands/results and concerns to `.superpowers/sdd/owner-prepared-issuance-report.md`. Do not commit. Controller will independently review the delta against pre-turn snapshots, then run broader owner/recovery/API compatibility selections before acceptance.
