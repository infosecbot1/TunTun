# C12 transactional owner-mutation authority report

## Scope

- Added `ProductionOwnerPasskeyAuthService.require_current_in_uow(uow, context, now)`.
- The method validates the exact request-context type and an aware zero-offset UTC time.
- It uses the supplied UoW to call the existing exact admin-principal/current-owner check, verifies the returned principal is exact and unchanged, then calls the existing WebAuthn session-authority SQL join.
- It returns the identical `OwnerRequestContext` and never opens, commits, or rolls back a UoW.
- `require_current_loopback_principal` now reuses this seam while preserving its public transaction ownership and principal return.

## TDD evidence

### RED

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_production_owner_passkeys.py -k owner_mutation_authority_uses_caller_uow_and_leaves_rollback_available
```

Observed before production implementation:

```text
FAILED test_owner_mutation_authority_uses_caller_uow_and_leaves_rollback_available
AttributeError: 'ProductionOwnerPasskeyAuthService' object has no attribute 'require_current_in_uow'
1 failed, 31 deselected, 1 warning in 7.64s
```

This was the expected missing-seam failure.

### GREEN

First focused successful rerun after the seam and rollback-test correction:

```text
1 passed, 31 deselected, 1 warning in 1.52s
```

Expanded focused authority regression:

```text
.venv/bin/pytest -q tests/integration/storage/test_production_owner_passkeys.py -k owner_mutation_authority
........... [100%]
11 passed, 31 deselected, 1 warning in 4.35s
```

Coverage includes the successful unchanged context, caller rollback after authority validation, stale owner/profile/session epochs, revoked credential, wrong RP, wrong origin, request-context substitution, exact context type, aware UTC time, and fail-closed substituted repository return.

## Regression and static evidence

Full real SQLCipher/synthetic WebAuthn passkey module:

```text
.venv/bin/pytest -q tests/integration/storage/test_production_owner_passkeys.py
42 passed, 1 warning in 129.74s (0:02:09)
```

The warning is the pre-existing `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.

Ruff lint:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py
All checks passed!
```

Ruff format initially reported only the newly added test block as needing formatting. Applied:

```text
.venv/bin/ruff format tests/integration/storage/test_production_owner_passkeys.py
1 file reformatted
```

Final format verification:

```text
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py
2 files already formatted
```

Strict mypy:

```text
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/auth/owner_passkeys.py
Success: no issues found in 1 source file
```

## Safety and ownership

- No commits or staging.
- No network, provider, hardware, Keychain, or real credential operations.
- Only the service, its focused integration tests, and this report were edited.
- Existing SQL authority checks were reused; no authority SQL was weakened or duplicated in production.
