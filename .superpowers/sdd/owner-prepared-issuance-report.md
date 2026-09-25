# Owner prepared-action confirmation/PIN issuance repair

## Scope and implementation

Implemented the bounded Phase1 issuance repair specified by
`owner-prepared-issuance-brief.md` and the Global Constraints in
`docs/superpowers/plans/2026-09-20-owner-prepared-issuance-expiry.md`.
Source inspection agreed with the supplied expiry audit. No scope expansion,
repository-contract change, API schema change, UI change, cleanup change, or new
recovery protocol was needed.

Only these existing files were changed by this task:

- `apps/core/src/tuntun_core/services/auth/owner_passkeys.py`
- `apps/core/src/tuntun_core/services/auth/local.py`
- `tests/integration/storage/test_production_owner_passkeys.py`

The owner confirmation/PIN entrypoints now sample trusted time after entering
their initial UoW, use `prepared_mutations.require_for_session`, and require the
returned row to remain open before deriving the binding or creating a local
challenge. Repository temporal errors remain stable; missing rows map to
`prepared_mutation_required`.

The narrowly typed `verify_owner_prepared_action` entrypoint accepts an exact
AuthenticationResponse, AdminSessionPrincipal, prepared UUID, and idempotency
UUID. It preserves the existing snapshot verifier and bounded, out-of-transaction
PIN KDF. Before KDF and again in the final locked UoW it validates:

- Current admin-session and owner authority.
- The exact prepared row/session/key with `created_at <= now < expires_at` and
  independently `state == open`.
- Prepared owner/profile/session generations and access mode against the live
  principal; existing loopback-only authority remains unchanged.
- Confirmation/PIN challenge factor, household, subject, and key, and the
  prepared proposal ID against the challenge binding.
- Every persisted proposal binding field against the challenge binding, including
  session, turn, key, resource, policy, and parameter commitment. Admin-backed
  proposals also retain their exact admin-session identity. Existing
  conversation-backed proposals remain supported.

Final trusted time is read only after acquiring the final UoW. All authority
checks precede `_verify_snapshot_in_uow` and grant insertion in that transaction.
The existing verifier still rereads and compares the exact challenge and
credential, records credential failures/successes, and inserts the grant. Its
PermissionError accounting commit and successful commit behavior are preserved.
The generic `verify`, generic owner `verify_owner_pin`, KDF executor/admission,
credential-management, WebAuthn, recovery, and grant-consumption code is unchanged.

## Test-first evidence

All negative lifecycle acceptance cases were introduced and run against the
unchanged production services before the repair. Tests use synthetic owners,
credentials, temporary migrated SQLCipher databases, deterministic trusted clocks,
and event-controlled final transaction-lock acquisition. No sleeps, network
reproduction, or standalone attack scripts were used.

Initial test harness corrections (not counted as RED evidence):

1. First focused collection exposed an incorrect StepUpGrantView import; changed
   it to the existing API dtos module.
2. Next focused run exposed strict pytest-asyncio fixture handling; changed the
   new async fixture to `pytest_asyncio.fixture`.
3. The first substantive RED run also exposed two proposal-clone fixture unique
   constraint errors; changed the synthetic clone's idempotency key so it is a
   valid persisted alternate proposal, then reran those cases before production
   edits.

Substantive RED command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py -q --tb=short -k owner_prepared_issuance
14 failed, 3 passed, 42 deselected, 1 warning in 22.92s
```

Twelve failures were the expected `DID NOT RAISE PermissionError`: six temporal
entry cases, two final-lock expiry cases, two final-state cases, confirmation
session revocation, and expiry during PIN KDF. The two proposal fixture errors
described above were excluded from this evidence. The two positive controls and
existing PIN session-revocation behavior passed.

Corrected/additional RED command, still before production edits:

```text
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py -q --tb=short -k 'owner_prepared_issuance and (proposal or authority or binding)'
7 failed, 1 passed, 55 deselected, 1 warning in 9.98s
```

All seven failures were the expected `DID NOT RAISE PermissionError`: alternate
prepared proposal, prepared authority drift, and persisted binding drift for
both factors, plus confirmation session revocation selected by the expression.
The PIN session-revocation control passed. This supplies expected RED evidence
for all eighteen new negative lifecycle cases.

First GREEN after implementation:

```text
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py -q --tb=short -k owner_prepared_issuance
21 passed, 42 deselected, 1 warning in 23.74s
```

The controller then requested additional positive compatibility controls for
admin-session-backed proposals and the HTTP PreparedMutationConfirmationRequest
subclass. Those controls were added without further production behavior changes.

Final focused GREEN:

```text
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py -q --tb=short -k owner_prepared_issuance
23 passed, 42 deselected, 1 warning in 28.22s
```

The 23 cases cover future-created, expired-open, and exact-expiry preparations
for both factors with zero new challenges/grants; valid exact binding and
assurance for both proposal-session formats/factors; expiry while acquiring the
final UoW; independent closed state; proposal, generation, and binding drift;
admin-session revocation; and expiry during real PIN verification with an
assertion that the transaction lock is not held. Final-boundary rejection cases
assert zero persisted grants and the single already-created challenge.

## Verification

Controller baseline (reported by controller; not repeated): both original
complete touched modules passed 100 tests in 47.36s with the known warning.

Full touched-module verification:

```text
.venv/bin/python -m pytest tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py -q --tb=short
123 passed, 1 warning in 73.15s (0:01:13)
```

Static commands:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/identity/test_local_authentication.py
4 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/services/auth/local.py apps/core/src/tuntun_core/services/auth/owner_passkeys.py
Success: no issues found in 2 source files

git diff --check
exit 0, no output
```

Initial Ruff reported only the new AsyncIterator import ordering; this was
corrected, and Ruff formatting was applied to the three changed code/test files.
Strict mypy was rerun after formatting and passed. Its existing configuration
note identifies unused sections for LocalAuthentication, Quartz, and Security.
Every successful pytest run retained the existing LangChainPendingDeprecationWarning
about the future `allowed_objects` default from LangGraph; it was not suppressed.

## Self-review and constraints

- Compared the production delta with controller snapshots under
  `/private/tmp/tuntun-owner-issuance-before.uzIsJa`; existing dirty edits are
  preserved. No stage, commit, reset, or cleanup operation was performed.
- `cmp` confirmed no changes to `test_local_authentication.py`, `persistence.py`,
  or `owner_auth_repositories.py` against those snapshots.
- No real database, secrets, Keychain, hardware, provider, dependency install,
  deployment, or production activation was used.
- No callback-based authority check, local-to-owner-service import cycle, or
  post-issuance authority check was introduced.
- Generic confirmation and owner PIN callers retain their previous entrypoints.
  Confirmation accepts the existing HTTP request subclass. The tests explicitly
  retain conversation-backed proposals and exercise the real admin-backed branch
  without fabricating a conversation row for its admin session.
- No unresolved implementation concern identified. Controller independently owns
  broader API/recovery compatibility verification and final review.
