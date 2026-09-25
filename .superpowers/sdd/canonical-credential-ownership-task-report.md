# Canonical credential ownership closure — Task 3 Steps 1–2 report

## Scope and ownership

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`
- Runtime ownership was explicitly transferred by ROOT after native standalone repair acceptance.
- Modified implementation paths:
  - `apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py`
  - `tests/integration/storage/test_production_owner_passkeys.py`
- No other production path, helper module, migration/table, restore/native-terminal path, auth policy, or fixture was changed.
- No Git writes, installs, network, real credentials, native authentication, installed-data readers, browser/device/VPN/settings/clock changes were performed.

## RED — before production edit

Exact command:

```sh
TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_production_owner_passkeys.py::test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids tests/integration/storage/test_production_owner_passkeys.py::test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity tests/integration/storage/test_production_owner_passkeys.py::test_canonical_nonowner_credential_preserves_eligible_ownership --tb=short
```

Exit: `1`

Raw output:

```text
FFF..                                                                    [100%]
=================================== FAILURES ===================================
_ test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids _
tests/integration/storage/test_production_owner_passkeys.py:2239: in test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids
    assert tuple(ownership_row) == (
E   AssertionError: assert ('unavailable...e, None, None) == ('closed_enro...000000009402')
E     
E     At index 0 diff: 'unavailable' != 'closed_enrolled'
E     Use -v to get more diff
_ test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity[unavailable] _
tests/integration/storage/test_production_owner_passkeys.py:2315: in test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity
    assert changed["state"] == "closed_enrolled"
E   AssertionError: assert 'unavailable' == 'closed_enrolled'
E     
E     - closed_enrolled
E     + unavailable
_ test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity[eligible] _
tests/integration/storage/test_production_owner_passkeys.py:2315: in test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity
    assert changed["state"] == "closed_enrolled"
E   AssertionError: assert 'eligible' == 'closed_enrolled'
E     
E     - closed_enrolled
E     + eligible
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3 failed, 2 passed, 1 warning in 1.86s
```

RED interpretation: the expected three owner-path assertions failed; both non-owner parameters passed. The initial failure was behavioral, not collection/import failure.

## GREEN — after minimal production edit

The production edit added the existing `close_ownership_in_tx` import and, immediately after the existing credential INSERT in `_insert_webauthn_credential`, invokes it only for `owner_admin`, raising `PermissionError("ownership_projection_unavailable")` if it does not close.

Exact focused command:

```sh
TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_production_owner_passkeys.py::test_passkey_registration_uses_contract_reserved_credential_and_ceremony_ids tests/integration/storage/test_production_owner_passkeys.py::test_canonical_owner_credential_closure_rolls_back_and_keeps_first_terminal_identity tests/integration/storage/test_production_owner_passkeys.py::test_canonical_nonowner_credential_preserves_eligible_ownership --tb=short
```

Final focused exit: `0`

Final focused raw output:

```text
.....                                                                    [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
5 passed, 1 warning in 2.35s
```

## Covering gate

Exact command:

```sh
TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_production_owner_passkeys.py tests/integration/storage/test_installation_ownership.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_transaction_outcomes.py --tb=short
```

Exit: `0` (terminal session handle `10770`, closed after completion)

Raw progress chunks:

```text
..........................................
..................
............ [ 50%]
.........................................................
.............   [100%]
```

Raw final output:

```text
.............   [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
142 passed, 1 warning in 101.21s (0:01:41)
```

The only warning in all pytest runs was the inherited `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`; no test or implementation warning was introduced.

## Static checks

Ruff initially reported one import-order issue and formatting for two wrapped assertions in the authored test path. The permitted path-local Ruff format correction was applied.

```text
.venv/bin/python -m ruff check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py tests/integration/storage/test_production_owner_passkeys.py
exit 0
All checks passed!
```

```text
.venv/bin/python -m ruff format --check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py tests/integration/storage/test_production_owner_passkeys.py
exit 0
2 files already formatted
```

```text
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py
exit 0
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file
```

## Self-review and handback

- Verified the closure block is inside `_insert_webauthn_credential`, after the unchanged INSERT and before `return record`.
- Owner credentials close `unavailable` or `eligible` in the caller-owned transaction; rollback removes both credential and projection changes; first terminal identity is preserved.
- Non-owner credentials perform no ownership read/update and preserve the full eligible row.
- Existing authenticated registration, challenge/ceremony reservation, WebAuthn verification, grants, transaction boundaries, and assertions remain intact.
- The accidental malformed post-format rerun containing a nonexistent test path exited `4`; it was immediately corrected and the exact focused command then exited `0`. It made no changes.
- No cleanup or terminal process remains. All runtime/test handles are closed.

All runtime ownership is handed back to ROOT. This report makes no restore, installation continuity, Phase 1, or acceptance claim.
