# Task 1 report: exact child-memory consent revocation

## Status

DONE_WITH_CONCERNS

Source and test scope are frozen. No commits or other Git writes were made. The
pre-existing 213-path dirty baseline was preserved; no unrelated path was edited.

## Implementation

- Made `replaced_receipt_id: UUID` a required keyword-only argument on the consent
  revocation port, cascade and every concrete biometric/cloud/search handler.
- `ConsentService._revoke_in_active_uow` passes the locked current granted receipt ID,
  not the new revoked receipt ID and not a later lookup.
- Added `ChildMemoryConsentRevocationHandler` beside the concrete identity revocation
  handlers and registered it for `CHILD_DURABLE_MEMORY` in the production Task 1
  identity builder.
- The handler rejects a wrong purpose, granted receipt, non-exact UUID, replacement ID
  equal to the new receipt, missing/mismatched guardian actor, or mismatched auth actor
  before entering its single `run_sync` callback.
- In that one transaction-local callback, it selects pending child memory proposals by
  exact proposal/version, household, child, captured guardian and old consent receipt;
  expires only exact pending memory decision actions; expires only exact open prepared
  mutations with matching proposal/admin-session/idempotency and no grant/claim/provider/
  receipt/execution evidence; then expires memory proposals as cancellation by the
  revoking actor. It does not shred or alter expiry/ciphertext/DEKs.
- Current-head tables are required directly. There is no optional-table fallback, new
  UoW, nested commit, external work, migration, or action-runtime dependency.

## TDD evidence

### RED

Command:

```text
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q \
  tests/integration/memory/test_child_memory_consent_revocation.py::\
test_real_child_consent_revoke_expires_proposal_captured_by_exact_old_receipt
```

Observed before production implementation:

```text
FF
AssertionError: assert ('pending', None, None) == ('expired', '<guardian-id>', None)
2 failed, 1 warning in 1.40s
```

This used the actual production identity composition, actual capture pipeline, real
`ConsentService.revoke`, currentness, SQLCipher head and both K2/N1 fixture variants.
The failure was the missing cancellation behavior, not an import or wiring error.

### First GREEN

Same command after the minimal handler and production registration:

```text
..                                                                       [100%]
2 passed, 1 warning in 1.20s
```

### Frozen focused regression

Command:

```text
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q \
  tests/integration/memory/test_child_memory_consent_revocation.py \
  tests/integration/memory/test_child_memory_proposal_authority.py \
  tests/unit/identity/test_consent.py \
  tests/integration/identity/test_consent_revocation.py \
  tests/integration/search/test_search_revocation.py \
  tests/integration/storage/test_prepared_expiry.py
```

Output:

```text
201 passed, 1 warning in 83.88s (0:01:23)
```

The warning is the inherited `LangChainPendingDeprecationWarning` from
`langgraph.checkpoint.serde.jsonplus`.

Coverage includes exact old versus new receipt, K2/N1, multiple decision action names,
same guardian with another child, adult/no-authority, wrong household/guardian/action/
resource/resource ID/receipt, terminal memory/action/prepared states, exact prepared
relationships, external-pending and executed evidence protection, unchanged bodies,
commitments, ciphertext, DEKs and expiry, audit-failure rollback of receipt plus
memory/action/prepared changes, currentness after revoke, later real grant without
reactivation, immutable capture rows/records, existing cloud/search/biometric behavior,
and the original prepared TTL cleanup semantics.

## Static verification

Commands:

```text
.venv/bin/ruff check <four owned production files> <three focused test files>
.venv/bin/ruff format --check <same files>
.venv/bin/mypy --strict \
  apps/core/src/tuntun_core/services/identity/consent.py \
  apps/core/src/tuntun_core/services/identity/revocation_handlers.py \
  apps/core/src/tuntun_core/services/search/route_authorization.py \
  apps/core/src/tuntun_core/bootstrap/container.py
```

Output:

```text
All checks passed!
7 files already formatted
Success: no issues found in 4 source files
```

Fresh final completion gate after source/test freeze repeated the new module plus
all three static commands: `20 passed, 1 inherited warning in 14.12s`, Ruff check
passed, all seven files were formatted, and strict production mypy again reported
no issues in four source files.

A separate strict mypy run over the three directly changed tests was not clean:
`105 errors in 6 files`. Most diagnostics are inherited missing-`py.typed`, imported
fixture and existing untyped-test errors; this new integration file also deliberately
uses untyped raw SQL fixture helpers. Production strict mypy is clean. No claim is made
that the repository's test typing debt was repaired.

## Files

Production:

- `apps/core/src/tuntun_core/services/identity/consent.py`
- `apps/core/src/tuntun_core/services/identity/revocation_handlers.py`
- `apps/core/src/tuntun_core/services/search/route_authorization.py`
- `apps/core/src/tuntun_core/bootstrap/container.py`

Tests:

- `tests/integration/memory/test_child_memory_consent_revocation.py` (new)
- `tests/integration/search/test_search_revocation.py`
- `tests/unit/identity/test_consent.py`

## Self-review

- Audited every consent-handler/cascade `apply_in_uow` implementation and direct caller
  found by `rg`; all now pass or accept the required keyword-only old receipt ID.
- Re-read the SQL in update order: prepared, action, then memory. Selectors remain exact
  while memory is pending. No cursor/result leaves the callback.
- Confirmed action subject is the captured guardian, never the child, and cancellation
  is bounded by memory resource ID rather than guardian-wide selection.
- Confirmed no `wrapped_dek`, ciphertext, nonce, expiry or immutable capture/record field
  is updated. The existing TTL reconciler retains shredding ownership.
- Confirmed production composition is exercised by the positive and rollback tests; the
  synthetic action/prepared rows are explicitly future-decision join fixtures and do
  not claim passkey authentication or successful memory approval.
- `git diff --check` is clean for tracked owned files; Ruff covers the new untracked test.

## Limitations and concerns

- The new focused integration module is large because it reuses the accepted production
  fixture while constructing exact synthetic future action/prepared join cases. I did
  not perform unrelated fixture extraction during this bounded security-sensitive slice.
- No live service, installed database, credentials, provider, robot, SSH, VPN or real
  passkey operation was performed. Credential-boundary `AuthContext` is used only for
  real consent setup/revoke, never as evidence of memory approval.
- This does not implement the later action-backed writer, guardian approval, record
  authority, recall/export, home setup, or Task 2.
